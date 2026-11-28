# 参与开发

欢迎提交 Issue 或 Pull Request。报告问题时请包含 macOS 版本、运行的命令、预期行为和实际错误；分享 `awake status` 输出前请检查是否包含你不想公开的进程信息。

主程序和安装脚本使用 macOS 自带的 Bash 3.2。运行工具不需要额外依赖；开发测试需要 Python 3，仅使用标准库。

在仓库根目录执行 `./scripts/package-macos.sh` 可生成 `dist/awake-macos.zip`。其中的 Awake.app 和命令行入口共用仓库根目录的 `awake`。应用的启动器、图标与版本信息位于 `macos/`。

在 macOS 仓库根目录运行：

```bash
python3 tests/test_awake.py
```

测试使用临时 HOME、创建短期 caffeinate 进程，并在结束时清理。`stop-all` 的确认执行测试将进程列表限制为测试自己的进程；不会停止其他应用的 caffeinate。不要在测试中移除这个隔离措施。

修改进程管理时，请保持 PID 身份核对、不执行状态文件内容、并发启动互斥以及安装配置幂等。涉及锁屏、合盖或特定 Agent 行为的测试，请注明实测设备与限制。
