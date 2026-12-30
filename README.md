# Hermes Desktop kit

Giải nén, cài một lần, rồi chạy. Không cần cài sẵn Python hay Node.

| | Linux / macOS | Windows |
|---|---|---|
| Cài (một lần) | `./hermes-install.sh` | `hermes-install.cmd` |
| Mở Desktop | `./hermes-start.sh` | `hermes-start.cmd` |
| Dùng CLI | `./hermes-start.sh cli` | `hermes-start.cmd cli` |
| Chạy riêng gateway (không mở cửa sổ) | `./hermes-start.sh gateway` | `hermes-start.cmd gateway` |
| Tự chạy gateway khi đăng nhập | `./hermes-start.sh cli gateway install` | `hermes-start.cmd cli gateway install` |
| Nhập API key, chọn model | `./hermes-start.sh cli setup` | `hermes-start.cmd cli setup` |

- Cần internet ở lần cài đầu và khoảng 5 GB trống. macOS cần Xcode Command Line Tools.
- Desktop tự khởi động gateway, nên không cần chạy riêng khi dùng Desktop. Xem trạng thái: `cli gateway status`; dừng: `cli gateway stop`.
- `--minimal` (Windows: `-Minimal`) bỏ Chromium và cua-driver.
- Cấu hình và lịch sử chat nằm ở `~/.hermes` (Windows: `%LOCALAPPDATA%\hermes`), không nằm trong thư mục này.
- Đổi chỗ thư mục được: lần mở sau sẽ tự sửa lại bản cài.
- Sửa code trong `app/` rồi chạy lại `hermes-start`: giao diện tự build lại khi có thay đổi.

## Có gì trong bản này

- **Nhà cung cấp LLM:** ChatGPT (đăng nhập) và OpenAI API, Claude (API key hoặc đăng nhập), Gemini (API key hoặc tài khoản Google AI Ultra), Kiro (qua Kiro CLI), LLM nội bộ (đăng nhập OIDC) và một endpoint tương thích OpenAI bất kỳ ("custom endpoint").
- **Không cần API key để cài và mở app:** gateway tự khởi động, Desktop kết nối được. Lần mở đầu chọn "I'll choose a provider later", rồi thêm nhà cung cấp trong Settings → Providers khi cần chat.
- **Đã bỏ:** Telegram, Discord, Slack, WhatsApp và mọi kênh nhắn tin khác, skill mạng xã hội, các nhà cung cấp LLM còn lại, tự kiểm tra cập nhật.
- **Có sẵn trong zip:** toàn bộ tool, 178 skill và plugin Gemini của Hermes. Khi cài chỉ tải runtime (Python, Node, Chromium...) và gói từ PyPI/npm.

## LLM nội bộ (NocoBase `plugin-ai-api`)

Đăng nhập bằng trình duyệt theo OIDC public client (PKCE, không có client secret). Hermes tự lấy, lưu và làm mới token rồi dùng nó để gọi `<địa chỉ>/api/ai-llm/v1`.

**1. Tạo client trên NocoBase** (Settings → OIDC applications):

| Mục | Giá trị |
|---|---|
| Provider | **Built-in** |
| Loại client | Public |
| Scopes | `openid profile email offline_access api` |
| Redirect URI | `http://127.0.0.1/callback`, bật "Allow dynamic loopback redirect port" |

Phải là provider **Built-in**: token của issuer tùy biến `/api/oidc` (`plugin-idp-oidc-provider`) chỉ gọi được UserInfo, không gọi được AI API. Nếu không bật được cổng động, đăng ký `http://127.0.0.1:8765/callback` và đặt `redirect_port: 8765`.

**2. Khai báo cho Hermes**, một trong hai cách:

- Cho mọi người dùng zip: điền `server_url` và `client_id` trong `app/plugins/model-providers/internal-llm/defaults.yaml` trước khi chạy `make-zip.sh`. Tên hiển thị cũng đổi ở đây.
- Cho một máy: sửa `~/.hermes/config.yaml` (giá trị ở đây thắng `defaults.yaml`), hoặc dùng lệnh `cli config set internal_llm.server_url https://...`.

```yaml
internal_llm:
  server_url: https://nocobase.example.com   # không kèm /api
  client_id: hermes-desktop
  role: ""            # role NocoBase muốn dùng; trống = role đầu tiên của tài khoản
  redirect_port: 0    # 0 = cổng trống bất kỳ
  # Máy chủ không phải NocoBase thì khai báo thẳng:
  # issuer: https://id.example.com
  # base_url: https://llm.example.com/v1
  # resource: https://llm.example.com/
```

**3. Đăng nhập:** Desktop → Settings → Providers → Internal LLM, hoặc dùng CLI:

```bash
./hermes-start.sh cli auth add internal-llm      # in URL đăng nhập và mở trình duyệt
./hermes-start.sh cli auth status internal-llm
./hermes-start.sh cli model                      # chọn model máy chủ cho phép
./hermes-start.sh cli auth logout internal-llm   # xóa trên máy và thu hồi token
```

Máy không có trình duyệt: thêm `--no-browser`, mở URL ở máy khác rồi dán lại địa chỉ callback.

## Kiro

Cần Kiro CLI chính thức: https://kiro.dev/docs/cli/installation/. Sau đó đăng nhập trong Settings → Providers → Kiro hoặc `cli auth add kiro`, rồi chọn model bằng `cli model`. Hermes gọi `kiro-cli acp` và để Kiro CLI giữ phiên đăng nhập. `KIRO_API_KEY` trong `~/.hermes/.env` cũng dùng được; `KIRO_CLI_PATH` chỉ tới tệp chạy nếu nó không nằm trong PATH.

`app/` là source Hermes đã bỏ test, tài liệu và cấu hình CI. Tạo file zip để phát hành: `./make-zip.sh`.
