# Hermes: mã nguồn trong bản kit

Mã nguồn của Hermes Agent (giấy phép MIT, xem `LICENSE`), chỉ giữ phần chạy Desktop và CLI. Cách cài và sử dụng nằm ở `README.md` của thư mục cha.

Desktop và CLI dùng chung một phần lõi Python. Vì vậy các thư mục có tên giống máy chủ như `gateway/` hay `tui_gateway/` vẫn cần có: Desktop gửi tin nhắn qua chúng.

| Thư mục | Dùng để |
|---|---|
| `apps/desktop/` | Ứng dụng Desktop: giao diện ở `src/`, phần Electron ở `electron/` |
| `apps/shared/` | Mã TypeScript dùng chung cho Desktop và giao diện dòng lệnh |
| `ui-tui/` | Giao diện toàn màn hình của CLI |
| `cli.py`, `hermes_cli/` | Các lệnh `hermes ...`, cấu hình, đăng nhập, API mà Desktop gọi (`web_routers/`) |
| `run_agent.py`, `agent/` | Vòng lặp của agent: gọi model, chạy tool, nén ngữ cảnh |
| `gateway/`, `tui_gateway/` | Tiến trình nền giữ phiên chat và kết nối Desktop, CLI |
| `tools/`, `toolsets.py`, `model_tools.py` | Tool của agent và cách gom nhóm tool |
| `terminal_backends/` | Nơi chạy lệnh: máy cục bộ, Docker, SSH, Daytona |
| `approval/`, `session_rules/` | Hỏi quyền trước lệnh nguy hiểm, quy tắc của phiên |
| `browser/`, `speech/`, `bots/` | Trình duyệt cho agent, giọng nói, Bot Mode và màn hình của bot |
| `cron/` | Việc chạy theo lịch |
| `skills/` | Skill cài sẵn |
| `plugins/`, `plugin-catalog/`, `hermes_sdk/`, `providers/` | Plugin (nhà cung cấp LLM, NocoBase, UTCP...) và API cho plugin |
| `persistence/`, `hermes_state*.py` | Lưu phiên chat và trạng thái bằng SQLite |
| `acp_adapter/` | Chạy Hermes trong trình soạn thảo (VS Code, Zed) qua giao thức ACP |
| `pm/` | Tải và cài Python, Node, thư viện khi chạy `hermes-install` |
| `hermes_platform/`, `hermes_secret_port/`, `utils/` | Thông tin máy, kho khóa bí mật, hàm tiện ích |
| `hermes_agent/` | Giữ đường dẫn import cũ cho plugin |
| `locales/` | Bản dịch của CLI |
| `scripts/` | Script build, cài đặt và chạy ứng dụng từ mã nguồn |
