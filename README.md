# AutoTest 自动测速插件 🚀

一键测试你所有 API 供应商的响应速度，自动切换到最快的线路，**即时生效，无需重启**。

**作者：Mon3tr**

## 使用方法

在聊天中发送以下命令即可触发：

```
测速
```

插件会自动：
1. 扫描所有已加载的 ChatCompletion API 供应商
2. 跳过你在黑名单中指定的供应商
3. 并发测速（超时 15 秒）
4. 把最快的设为全局默认 API
5. 写入配置文件，重启后依然生效

> 已在**自定义规则**中指定独立 API 的会话不受影响。

## 黑名单功能 🚫

你可以在插件专有的 WebUI 页面中勾选哪些 API 要拉黑。

### 配置入口

**WebUI → 插件 → 已安装 → astrbot_plugin_autotest → 点插件名进入详情 → 右上角「Pages」→ 黑名单管理**

### 使用方式

页面会列出你**所有已加载的 API 供应商**（不分类型），直接勾选想要拉黑的即可：

- ✅ 勾选 = 拉黑，测速时自动跳过
- 点击「保存」即时生效，无需重启
- 支持全选 / 全不选 / 刷新

### 效果

- 测速时直接跳过黑名单中的供应商
- 即使它是实际最快的，也不会被切换为默认
- 随时在页面中修改，即时生效

## 示例输出

```
用户: 测速
Bot: 🔍 正在扫描加载中的 API 供应商...
Bot: ⏭️ 已跳过 2 个黑名单供应商
Bot: 📡 将对 35 个供应商并发测速（超时15秒）...
Bot: 🚀 所有请求已发出，等待最快响应...
Bot: 📊 测速结果：
  ✅ [nvidia_1/deepseek-ai/deepseek-v4-flash] 0.97s
  ✅ [deepseek/deepseek-chat] 1.06s
  ✅ [nvidia/deepseek-ai/deepseek-v4-flash] 2.63s
Bot: 🏆 最快: [nvidia_1/deepseek-ai/deepseek-v4-flash] (0.97s)
Bot: ✅ 已切换全局默认 API 到 [nvidia_1/deepseek-ai/deepseek-v4-flash]！
Bot: 💾 已写入配置文件，重启后依然生效。
```

## 配置要求

- AstrBot 版本 >= 4.16
- 已配置至少一个 API 供应商（Chat Completion 类型）

## 注意事项

- 只测试 **Chat Completion** 类型，不会碰 embedding、语音等其他类型
- 测试使用轻量请求（prompt = "一"，max_tokens = 5），不会消耗大量配额
- 黑名单修改后即时生效，无需重启

## 文件结构

```
astrbot_plugin_autotest/
├── main.py                  # 插件主体代码
├── metadata.yaml            # 插件元数据
├── _conf_schema.json        # WebUI 配置项定义
├── logo.png                 # 插件图标
├── pages/
│   └── 黑名单管理/
│       └── index.html       # 黑名单勾选页面
└── README.md                # 本文件
```
