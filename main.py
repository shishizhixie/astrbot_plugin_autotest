import asyncio
import json
import os
import time

from quart import jsonify, request

from astrbot.api.event import filter, AstrMessageEvent
from astrbot.api.star import Context, Star
from astrbot.api import logger
from astrbot.api.provider import ProviderType


TIMEOUT = 30

PLUGIN_NAME = "astrbot_plugin_autotest"


class AutoTestPlugin(Star):
    def __init__(self, context: Context, config: dict | None = None):
        super().__init__(context)
        plugin_dir = os.path.dirname(os.path.abspath(__file__))
        plugins_dir = os.path.dirname(plugin_dir)
        data_dir = os.path.dirname(plugins_dir)
        self.config_dir = os.path.join(data_dir, "config")
        self.plugin_data_dir = os.path.join(data_dir, "plugin_data", PLUGIN_NAME)
        os.makedirs(self.plugin_data_dir, exist_ok=True)

        self.blacklist = []
        if config:
            raw = config.get("blacklist", [])
            if isinstance(raw, list):
                self.blacklist = [str(x).strip() for x in raw if str(x).strip()]
            elif isinstance(raw, str):
                self.blacklist = [x.strip() for x in raw.split("\n") if x.strip()]

        self._register_api(context)

        if self.blacklist:
            logger.info(f"AutoTest: 黑名单已加载 ({len(self.blacklist)} 条)")

    def _register_api(self, context):
        routes = [
            ("/providers", self._api_get_providers, ["GET"]),
            ("/config", self._api_get_config, ["GET"]),
            ("/config", self._api_save_config, ["POST"]),
        ]
        for route, handler, methods in routes:
            context.register_web_api(
                f"/{PLUGIN_NAME}{route}", handler, methods,
                f"AutoTest: {handler.__name__}",
            )

    async def _api_get_providers(self):
        inst_map = self.context.provider_manager.inst_map
        if not inst_map:
            return jsonify({"status": "ok", "data": []})
        providers = []
        for pid in inst_map:
            providers.append({"id": pid, "blacklisted": pid in self.blacklist})
        providers.sort(key=lambda x: x["id"])
        return jsonify({"status": "ok", "data": providers})

    async def _api_get_config(self):
        return jsonify({"status": "ok", "data": {"blacklist": self.blacklist}})

    async def _api_save_config(self):
        try:
            body = await request.get_json()
            new_blacklist = body.get("blacklist", [])
            if not isinstance(new_blacklist, list):
                return jsonify({"status": "error", "message": "blacklist 必须是数组"})
            self.blacklist = [str(x).strip() for x in new_blacklist if str(x).strip()]

            # 同步写入配置文件（兼容 AstrBot 配置系统格式）
            config_path = os.path.join(self.config_dir, f"{PLUGIN_NAME}_config.json")
            if os.path.exists(config_path):
                with open(config_path, encoding="utf-8-sig") as f:
                    cfg = json.load(f)
            else:
                cfg = {}
            cfg["blacklist"] = self.blacklist
            with open(config_path, "w", encoding="utf-8-sig") as f:
                json.dump(cfg, f, indent=4, ensure_ascii=False)

            logger.info(f"AutoTest: 黑名单已更新 ({len(self.blacklist)} 条)")
            return jsonify({"status": "ok", "data": {"count": len(self.blacklist)}})
        except Exception as e:
            logger.error(f"AutoTest: 保存黑名单失败: {e}")
            return jsonify({"status": "error", "message": str(e)})

    def _is_blacklisted(self, pid):
        return pid in self.blacklist

    @filter.command("测速")
    async def autotest(self, event: AstrMessageEvent):
        yield event.plain_result("🔍 正在扫描加载中的 API 供应商...")

        provider_insts = self.context.provider_manager.provider_insts
        inst_map = self.context.provider_manager.inst_map

        if not provider_insts or not inst_map:
            yield event.plain_result("❌ 未检测到已加载的 API 供应商。")
            return

        chat_providers = []
        skipped = []
        for prov in provider_insts:
            for pid in inst_map:
                if inst_map[pid] is prov:
                    if self._is_blacklisted(pid):
                        skipped.append(pid)
                    else:
                        chat_providers.append(pid)
                    break

        if skipped:
            yield event.plain_result(f"⏭️ 已跳过 {len(skipped)} 个黑名单供应商")

        if not chat_providers:
            yield event.plain_result("❌ 没有可用的供应商。")
            return

        yield event.plain_result(f"📡 将对 {len(chat_providers)} 个供应商并发测速（超时{TIMEOUT}秒）...")

        async def test_one(pid):
            try:
                t0 = time.time()
                resp = await asyncio.wait_for(
                    self.context.llm_generate(chat_provider_id=pid, prompt="一"),
                    timeout=TIMEOUT
                )
                t = time.time() - t0
                return (pid, round(t, 3), True, "")
            except asyncio.TimeoutError:
                return (pid, 0, False, "⏰ 超时")
            except Exception as e:
                return (pid, 0, False, str(e)[:60])

        tasks = {pid: asyncio.create_task(test_one(pid)) for pid in chat_providers}
        pending = set(tasks.values())

        yield event.plain_result("🚀 所有请求已发出，等待最快响应...")

        fastest_pid = None
        fastest_time = None
        results = []

        while pending:
            done, pending = await asyncio.wait(
                pending, return_when=asyncio.FIRST_COMPLETED
            )
            for task in done:
                pid, t, ok, err = task.result()
                if ok:
                    results.append(f"  ✅ [{pid}] {t:.2f}s")
                    if fastest_pid is None or t < fastest_time:
                        fastest_pid = pid
                        fastest_time = t
                else:
                    results.append(f"  ❌ [{pid}] {err}")

        yield event.plain_result("📊 测速结果：\n" + "\n".join(results))

        if fastest_pid is None:
            yield event.plain_result("❌ 所有供应商测试失败。")
            return

        if self._is_blacklisted(fastest_pid):
            yield event.plain_result(f"⚠️ 最快 [{fastest_pid}] 在黑名单中，不进行切换。")
            return

        yield event.plain_result(f"🏆 最快: [{fastest_pid}] ({fastest_time:.2f}s)")

        try:
            await self.context.provider_manager.set_provider(
                fastest_pid, ProviderType.CHAT_COMPLETION
            )
            yield event.plain_result(f"✅ 已切换全局默认 API 到 [{fastest_pid}]")

            changed = await self._set_default(fastest_pid)
            if changed:
                yield event.plain_result("💾 已写入配置文件，重启后依然生效。")
        except Exception as e:
            yield event.plain_result(f"⚠️ 切换失败：{e}")

    async def _set_default(self, pid):
        n = 0
        try:
            if not os.path.isdir(self.config_dir):
                return n
            for fn in os.listdir(self.config_dir):
                if not fn.startswith("abconf_") or not fn.endswith(".json"):
                    continue
                fp = os.path.join(self.config_dir, fn)
                try:
                    with open(fp, encoding="utf-8-sig") as f:
                        cfg = json.load(f)
                except (json.JSONDecodeError, OSError):
                    continue
                ps = cfg.get("provider_settings")
                if not isinstance(ps, dict):
                    cfg["provider_settings"] = {}
                    ps = cfg["provider_settings"]
                if ps.get("default_provider_id") == pid:
                    continue
                ps["default_provider_id"] = pid
                with open(fp, "w", encoding="utf-8") as f:
                    json.dump(cfg, f, indent=2, ensure_ascii=False)
                n += 1
                logger.info(f"AutoTest: {fn}: default -> {pid}")
        except Exception as e:
            logger.error(f"AutoTest: _set_default error: {e}")
        return n
