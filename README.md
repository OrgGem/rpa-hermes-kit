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

- Cần internet, hoặc [kho gói nội bộ](#kho-gói-nội-bộ-npm-pypi-nodejs), ở lần cài đầu và khoảng 5 GB trống. Mạng phải qua proxy: xem [Proxy HTTP](#proxy-http-để-ra-internet). macOS cần Xcode Command Line Tools.
- Desktop tự khởi động gateway, nên không cần chạy riêng khi dùng Desktop. Xem trạng thái: `cli gateway status`; dừng: `cli gateway stop`.
- `--minimal` (Windows: `-Minimal`) bỏ Chromium và cua-driver.
- Cấu hình và lịch sử chat nằm ở `~/.hermes` (Windows: `%LOCALAPPDATA%\hermes`), không nằm trong thư mục này.
- Gỡ cài đặt: chạy `cli gateway stop` (và `cli gateway uninstall` nếu đã bật tự chạy khi đăng nhập), rồi xóa thư mục này. Xóa thêm thư mục cấu hình ở dòng trên nếu muốn bỏ cả lịch sử chat, đăng nhập và runtime. Trên Linux còn lối tắt `~/.local/share/applications/com.nousresearch.hermes.desktop`.
- Đổi chỗ thư mục được: lần mở sau sẽ tự sửa lại bản cài.
- Sửa code trong `app/` rồi chạy lại `hermes-start`: giao diện tự build lại khi có thay đổi.

## Có gì trong bản này

- **Nhà cung cấp LLM:** ChatGPT (đăng nhập) và OpenAI API, Claude (API key hoặc đăng nhập), Gemini (API key hoặc tài khoản Google AI Ultra), Kiro (qua Kiro CLI), LLM nội bộ (đăng nhập OIDC) và một endpoint tương thích OpenAI bất kỳ ("custom endpoint").
- **Không cần API key để cài và mở app:** gateway tự khởi động, Desktop kết nối được. Lần mở đầu chọn "I'll choose a provider later", rồi thêm nhà cung cấp trong Settings → Providers khi cần chat.
- **Skill từ NocoBase:** Hermes Market liệt kê và cài skill từ Skill Registry của tổ chức, thay cho các kho công cộng trên internet.
- **Đã bỏ:** Telegram, Discord, Slack, WhatsApp và mọi kênh nhắn tin khác, skill mạng xã hội, các nhà cung cấp LLM còn lại, trang About & Updates cùng mọi nút cập nhật trong Desktop, danh mục skill/plugin công cộng trong Desktop.
- **Đã bỏ liên kết tài liệu:** mọi nút và liên kết mở trang tài liệu, hỗ trợ, mã nguồn bên ngoài trong Desktop. Trang đăng nhập và liên kết nằm trong nội dung chat vẫn mở được.
- **Đã bỏ GitHub:** tạo/xem pull request, lệnh `gh`, `GITHUB_TOKEN`, skill `github`, cài skill/plugin từ GitHub, webhook trả lời vào GitHub, `cli update`. Git cục bộ (commit, nhánh, worktree, push) vẫn dùng được; plugin cài được bằng URL Git của máy chủ riêng.
- **Đã bỏ Hugging Face:** nhà cung cấp LLM Hugging Face, trang Local models, tải trace lên Hugging Face, tự tải model faster-whisper (xem [Nhận dạng giọng nói tại máy](#nhận-dạng-giọng-nói-tại-máy)).
- **Đã bỏ tài khoản và thanh toán Nous:** đăng nhập Nous Portal, gói miễn phí, trang Billing, Hermes Cloud, chuyển dữ liệu lên cloud, trang Web access, ứng dụng kết nối qua Nous (Gmail, Notion...), các dòng "Nous Subscription" trong `cli tools`, lệnh `cloud`, `connectors`, `login`, `gateway enroll`, `/billing`, `/login`. Hệ quả: tạo ảnh và giọng nói trên đám mây cần khóa API của chính nhà cung cấp; muốn nối ứng dụng ngoài thì dùng MCP hoặc [UTCP](#thêm-api-cho-agent-bằng-json-utcp).
- **Đã bỏ khác:** tải theme từ VS Code Marketplace và thú ảo (pet). 14 bộ theme có sẵn và phần cá nhân hóa vẫn còn.
- **Đã bỏ gửi dữ liệu về Nous:** chia sẻ số liệu sử dụng, tải gói chẩn đoán lên máy chủ Nous. Thay bằng nút **Copy debug report** trong Desktop (Settings → System) và lệnh `cli debug share`: báo cáo chỉ nằm trên máy, khóa bí mật được che.
- **Đã bỏ tải danh mục model lúc khởi động:** app dùng bản chụp danh mục của models.dev (giấy phép MIT) đi kèm trong zip. Muốn dùng máy chủ riêng thì đặt `models_dev.url` hoặc `model_catalog.url` trong `~/.hermes/config.yaml`.
- **Đã tắt kiểm tra chính tả trên Windows và Linux:** Chromium tải từ điển từ máy chủ của Google. macOS dùng bộ kiểm tra có sẵn của hệ điều hành nên vẫn hoạt động.
- **Đã bỏ hình ảnh Hermes cũ:** tranh nền, cánh chim, ảnh nhân vật, bộ ảnh đại diện vẽ sẵn, icon pixel, logo và icon ứng dụng cũ.
- **Đã bỏ phần không dùng cho Desktop và CLI:** giao diện web cũ (thư mục `web/`; lệnh `cli dashboard` không còn trang để mở), toàn bộ cơ chế tự cập nhật của Desktop, phần nối với Nous cloud (`gateway/relay`, `cloud_agents`), chạy lệnh trên Modal và Vercel, công cụ kiểm tra và phát hành của nhóm phát triển Hermes, công cụ tạo dữ liệu huấn luyện (`batch_runner.py`...). Lệnh của agent vẫn chạy được tại máy, trong Docker, qua SSH hoặc Daytona.
- **Có sẵn trong zip:** toàn bộ tool, 177 skill và plugin Gemini của Hermes. Khi cài chỉ tải runtime (Python, Node, Chromium...) và gói từ PyPI/npm.

## LLM nội bộ (NocoBase `plugin-ai-api`)

Hermes mở trang đăng nhập NocoBase trong trình duyệt (OIDC public client, PKCE, không có client secret). Đăng nhập xong, tab tự đóng, còn phần CLI/gateway lấy token, lưu lại, tự làm mới và dùng nó làm bearer token gọi `<địa chỉ>/api/ai-llm/v1`.

**1. Tạo client trên NocoBase** (Settings → OIDC applications):

| Mục | Giá trị |
|---|---|
| Provider | **Built-in** |
| Loại client | Public |
| Scopes | `openid profile email offline_access api` |
| Redirect URI | `http://127.0.0.1/callback`, bật "Allow dynamic loopback redirect port" |

NocoBase có hai chế độ, chỉ **Built-in** dùng được ở đây:

| Chế độ | Issuer | Token gọi được API |
|---|---|---|
| **Built-in** (Public client, có scope `api`) | `<địa chỉ>/api` | Có |
| Custom OIDC provider (`plugin-idp-oidc-provider`) | `<địa chỉ>/api/oidc` | Không, chỉ UserInfo |

Chọn nhầm chế độ, thiếu scope hoặc sai redirect URI thì Hermes báo ngay chỗ cần sửa, trước khi mở trình duyệt. Role của người dùng cũng phải được bật AI API trong Users & Permissions.

Nếu không bật được cổng động, đăng ký `http://127.0.0.1:8765/callback` và đặt `redirect_port: 8765`.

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

Phiên đăng nhập kéo dài tới đâu do chính sách token của NocoBase quyết định; hết hạn thì đăng nhập lại. Trình duyệt chỉ cho tab tự đóng khi trong tab chưa mở trang nào khác, nên nếu đăng nhập qua một trang SSO khác thì tab có thể còn mở; đóng tay là được, token vẫn đã lưu.

Máy không có trình duyệt: thêm `--no-browser`, mở URL ở máy khác rồi dán lại địa chỉ callback.

## Skill từ NocoBase (`plugin-skill-registry`)

Desktop → Hermes Market → Skills có mục **NocoBase Skill Registry**: tìm, xem trước, cài, cập nhật và gỡ skill. Địa chỉ và phiên đăng nhập lấy từ mục LLM nội bộ ở trên, không phải khai báo thêm.

**Trên NocoBase:** bật truy cập công khai (public access) trong phần cài đặt của Skill Registry, hoặc đặt `SKILL_REGISTRY_PUBLIC_ENABLED=true`. Khi tắt, máy chủ từ chối cả người đã đăng nhập. "Công khai" ở đây là mở API đọc, quyền xem từng skill vẫn giữ nguyên:

| Người dùng | Thấy |
|---|---|
| Chưa đăng nhập | Skill công khai |
| Đã đăng nhập Internal LLM | Thêm skill của chính mình và skill được chia sẻ cho mình |

- Chỉ cài bản mới nhất của kênh `stable`. Skill nằm ở `~/.hermes/skills/nocobase/`, dùng được từ cuộc chat mới.
- Trước khi cài, Hermes kiểm SHA-256, quét bảo mật và liệt kê từng tệp. Cảnh báo mức cao phải tick đồng ý; mức nghiêm trọng (ví dụ `curl ... | bash`) thì bị chặn.
- Skill Python/Node.js của Skill Hub chạy trên máy người dùng với quyền của họ, **không** có sandbox như trên NocoBase, nên luôn phải tick đồng ý. Máy cần có `python3` (hoặc `node`) và các gói mà skill khai báo; Hermes không tự cài các gói này.
- Sửa skill đã cài rồi cập nhật hoặc gỡ: Hermes báo trước là phần sửa sẽ mất.
- Tắt mục này: `cli plugins disable nocobase-skills`.

Dòng lệnh dùng cùng registry này, không còn đọc các kho công cộng (skills.sh, ClawHub, GitHub...):

```bash
./hermes-start.sh cli skills search <từ khóa>    # hoặc browse để xem hết
./hermes-start.sh cli skills inspect acme/bao-cao
./hermes-start.sh cli skills install acme/bao-cao
./hermes-start.sh cli skills check               # có bản mới không
./hermes-start.sh cli skills update
./hermes-start.sh cli skills uninstall bao-cao
```

- Skill có cảnh báo mức cao thì lệnh dừng và in cảnh báo; đọc xong, chạy lại với `--force` để đồng ý. Mức nghiêm trọng thì `--force` cũng không cài được.
- `/skills` trong chat và tool quản lý skill của agent cũng tìm ở registry này.
- Vẫn cài được một skill từ URL `https://.../SKILL.md` của máy chủ riêng; liên kết GitHub bị từ chối.

## Cá nhân hóa giao diện

Giao diện mặc định theo phong cách Apple: nền trắng hoặc xám than, thẻ bo góc, màu nhấn xanh, icon nét mảnh. Chữ dùng San Francisco trên macOS; Windows và Linux dùng Inter đi kèm app, vì Apple không cho phép phân phối lại San Francisco.

Desktop → Settings → Appearance:

| Mục | Đổi được gì |
|---|---|
| Theme | Sáng/tối, màu nhấn (có bảng chọn màu riêng) và 14 bộ theme |
| App name | Tên trên thanh bên, tiêu đề cửa sổ, khay hệ thống và trong câu chữ của app, tối đa 40 ký tự |
| Logo | Ảnh PNG, JPEG, WebP hoặc SVG; dùng cho thanh bên, màn hình chờ, icon cửa sổ và khay hệ thống |
| Background picture | Ảnh nền của riêng bạn, dùng với mọi theme, chỉnh độ rõ 10–60% |
| Chat Font | Font bất kỳ đã cài trên máy |

- Lưu trên máy này, trong `~/.hermes/branding/` và `~/.hermes/ui-preferences.json`; ảnh không gửi đi đâu.
- Vẫn giữ tên gốc: lối tắt trên màn hình và tin nhắn bạn gõ.
- Ảnh nền chỉ hiện ở giao diện mới (Redesigned interface).

## Kho gói nội bộ (npm, PyPI, Node.js)

Máy không ra được internet vẫn cài và chạy được nếu tổ chức có Nexus, Artifactory, devpi... làm proxy. Điền địa chỉ vào `registries.conf` cạnh tệp cài **trước khi chạy `make-zip.sh`**, mọi máy cài từ zip đó dùng luôn:

```ini
npm_registry    = https://nexus.example.com/repository/npm/
pypi_index      = https://nexus.example.com/repository/pypi/simple
node_mirror     = https://nexus.example.com/repository/nodejs
github_mirror   = https://nexus.example.com/repository/github
chromium_mirror = https://nexus.example.com/repository/playwright
```

| Dòng | Loại kho trên Nexus | Proxy tới | Dùng cho |
|---|---|---|---|
| `npm_registry` | npm (proxy) | `https://registry.npmjs.org` | npm, pnpm, giao diện Desktop, MCP chạy bằng `npx` |
| `pypi_index` | PyPI (proxy) | `https://pypi.org` | thư viện Python, `pip`, MCP chạy bằng `uvx` |
| `node_mirror` | raw (proxy) | `https://nodejs.org/dist` | bộ cài Node.js |
| `github_mirror` | raw (proxy) | `https://github.com` | bộ cài Python, uv, Electron, ripgrep, ffmpeg... |
| `chromium_mirror` | raw (proxy) | `https://cdn.playwright.dev` | Chromium; không cần nếu cài `--minimal` |

- Để trống dòng nào thì dòng đó dùng kho công cộng. Chỉ riêng npm, PyPI và Node.js thì chưa đủ để cài: Python và Electron chỉ phát hành trên GitHub.
- Đổi cho riêng một máy: chép tệp vào `~/.hermes/registries.conf` (Windows: `%LOCALAPPDATA%\hermes`). Dòng có giá trị ở đó thắng dòng trong zip; biến môi trường (`npm_config_registry`, `PIP_INDEX_URL`...) thắng cả hai.
- Tệp tải về vẫn được đối chiếu mã băm ghi sẵn trong zip, nên kho nội bộ không thể đưa vào bản khác.
- **Đăng nhập:** đừng ghi mật khẩu vào `registries.conf` vì tệp này đi theo zip. npm đọc `~/.npmrc` (`//nexus.example.com/repository/npm/:_authToken=...`), PyPI đọc `~/.netrc` (`machine nexus.example.com login ... password ...`). Ba kho raw phải cho đọc không cần đăng nhập.
- Chứng chỉ do tổ chức tự ký: cài vào kho chứng chỉ của hệ điều hành, npm và uv tự dùng.
- macOS lấy ffmpeg từ `ffmpeg.martin-riedl.de`, địa chỉ này chưa có dòng cấu hình nên cần mở riêng.

## Proxy HTTP để ra internet

Bình thường Hermes dùng proxy trong biến môi trường (`HTTPS_PROXY`, `HTTP_PROXY`). Nếu máy không cho lấy proxy hoặc tài khoản proxy (dùng PAC, proxy đòi đăng nhập...), ghi vào `proxy.conf`. Hermes tự đưa vào môi trường của phần cài đặt, backend Python và mọi lệnh nó gọi (uv, npm, git, terminal, MCP), không đổi cài đặt của máy.

1. **Dùng chung cho mọi máy:** điền `proxy` và `no_proxy` vào `proxy.conf` cạnh tệp cài trước khi chạy `make-zip.sh`.
2. **Riêng từng máy, kể cả tài khoản:** tạo `~/.hermes/proxy.conf` (Windows: `%LOCALAPPDATA%\hermes\proxy.conf`) trước khi cài, chỉ cần các dòng muốn đổi:

```ini
proxy    = http://proxy.example.com:8080
username = ten.dang.nhap
password = mat-khau
no_proxy = .example.local, nocobase.example.com
```

- **Mật khẩu:** ghi nguyên văn, không cần mã hóa ký tự đặc biệt (`@`, `:`, `%`...). Tài khoản có dấu tiếng Việt thì một số tính năng không gửi được. `proxy.conf` cạnh tệp cài đi theo zip nên không nhận `username`, `password`: Hermes báo lỗi, `make-zip.sh` dừng. Tệp của từng máy là văn bản thường, trên Linux/macOS nên chạy `chmod 600 ~/.hermes/proxy.conf`. Lệnh do agent chạy cũng nhận proxy này nên đọc được mật khẩu; nên dùng tài khoản chỉ có quyền ra proxy.
- **`no_proxy`:** `localhost` và dải IP nội bộ có sẵn. Ghi thêm tên miền của NocoBase và kho gói nội bộ. Kho npm gọi bằng IP thì ghi đúng IP đó, vì npm không hiểu dải IP.
- **Thứ tự ưu tiên:** proxy trong biến môi trường hoặc trong `~/.hermes/.env` thắng `proxy.conf`; tệp của máy thắng tệp trong zip, theo từng dòng.
- **Sau khi sửa:** đóng hẳn ứng dụng (và `hermes gateway` nếu đang chạy) rồi mở lại.
- **Giới hạn:** chỉ hỗ trợ proxy HTTP không đăng nhập hoặc đăng nhập kiểu Basic. Proxy chỉ nhận NTLM/Kerberos cần một proxy trung gian trên máy (Px, CNTLM), rồi ghi địa chỉ của nó, ví dụ `http://127.0.0.1:3128`. Trang web hiện ngay trong cửa sổ Desktop (khung xem trước, trang đăng nhập) do Chromium tải, vẫn theo proxy của hệ điều hành.

## Kiro

Cần Kiro CLI chính thức: https://kiro.dev/docs/cli/installation/. Sau đó đăng nhập trong Settings → Providers → Kiro hoặc `cli auth add kiro`, rồi chọn model bằng `cli model`. Hermes gọi `kiro-cli acp` và để Kiro CLI giữ phiên đăng nhập. `KIRO_API_KEY` trong `~/.hermes/.env` cũng dùng được; `KIRO_CLI_PATH` chỉ tới tệp chạy nếu nó không nằm trong PATH.

## Thêm API cho agent bằng JSON (UTCP)

UTCP mô tả API bằng một tệp JSON; agent gọi thẳng HTTP tới API đó, không cần dựng MCP server. Mỗi API thành một nhóm tool `utcp__<tên>__<thao tác>`. Dùng được ba loại mô tả (JSON hoặc YAML, từ tệp hay URL):

- **UTCP manual**: có mảng `tools`, xem mẫu dưới.
- **OpenAPI 3.x / Swagger 2.0**: tự chuyển thành UTCP.
- **UTCP client config**: có `manual_call_templates`.

```bash
./hermes-start.sh cli utcp add crm.json                # hoặc một URL
./hermes-start.sh cli utcp add https://api.example.com/openapi.json --name crm --only 'orders*'
./hermes-start.sh cli utcp set crm                     # hỏi các khóa còn thiếu
./hermes-start.sh cli utcp show crm                    # tool, biến, tùy chọn
./hermes-start.sh cli utcp call crm get_order '{"id": "42"}'   # tự gọi thử
./hermes-start.sh cli utcp refresh crm                 # đọc lại mô tả từ nguồn
./hermes-start.sh cli utcp remove crm
```

Thêm hoặc đổi API xong thì mở chat mới để agent thấy tool.

Mẫu UTCP manual:

```json
{
  "utcp_version": "1.0.1",
  "manual_version": "1.0.0",
  "tools": [
    {
      "name": "get_order",
      "description": "Lấy một đơn hàng theo mã",
      "inputs": {
        "type": "object",
        "properties": { "id": { "type": "string" }, "expand": { "type": "string" } },
        "required": ["id"]
      },
      "tool_call_template": {
        "call_template_type": "http",
        "http_method": "GET",
        "url": "https://crm.example.com/api/orders/{id}",
        "auth": {
          "auth_type": "api_key",
          "api_key": "Bearer ${API_KEY}",
          "var_name": "Authorization",
          "location": "header"
        }
      }
    },
    {
      "name": "create_order",
      "description": "Tạo đơn hàng",
      "inputs": {
        "type": "object",
        "properties": { "body": { "type": "object", "properties": { "customer": { "type": "string" } } } },
        "required": ["body"]
      },
      "tool_call_template": {
        "call_template_type": "http",
        "http_method": "POST",
        "url": "https://crm.example.com/api/orders",
        "body_field": "body",
        "auth": { "auth_type": "basic", "username": "${USERNAME}", "password": "${PASSWORD}" }
      }
    }
  ]
}
```

- Tham số trùng tên với `{...}` trong `url` vào đường dẫn, `body_field` vào thân yêu cầu, `header_fields` vào header, còn lại thành query.
- `auth_type`: `api_key` (`location`: `header`, `query`, `cookie`), `basic`, `oauth2` (client credentials: `token_url`, `client_id`, `client_secret`, `scope`).
- Đừng ghi khóa vào JSON, hãy viết `${TÊN_BIẾN}`. Giá trị nằm trong `~/.hermes/.env` dưới tên `UTCP_<TÊN API>_<TÊN BIẾN>`, nên một API không đọc được khóa của API khác.
- Agent hỏi bạn trước khi gọi mọi thao tác không phải GET. Chọn "Always allow" trên thẻ duyệt, hoặc đổi cho cả API bằng `utcp set crm --ask never|writes|always`. Tác vụ chạy không người trực (routine, `chat -q`) cần `never` mới ghi được dữ liệu.
- Chỉ chấp nhận https, trừ địa chỉ trên chính máy này. API nội bộ dùng http: thêm `--allow-http`.
- Chưa hỗ trợ: tải tệp lên (multipart) và các kiểu gọi `cli`, `mcp`, `sse`, `streamable_http`; các tool đó bị bỏ qua và được liệt kê khi thêm.
- Tệp nằm ở `~/.hermes/utcp/<tên>.json`, sửa tay được.

## Nhận dạng giọng nói tại máy

Mặc định Hermes chuyển giọng nói thành chữ ngay trên máy bằng TinyASR, ngôn ngữ mặc định là tiếng Việt. Không gửi âm thanh đi đâu. Dùng cho nút micro và Voice Chat của Desktop, và `/voice` của CLI.

**Chép model một lần trước khi dùng.** Model không nằm trong zip, Hermes cũng không tự tải. Lấy file trong thư mục `models` của [TinyASR](https://github.com/dkaraush/tinyasr), để nguyên tên và không cần giải nén:

| Ngôn ngữ | File |
|---|---|
| Tiếng Việt | `vi.tzf.gz` (37 MB) |
| Tiếng Anh | `en-es-it-pt.tzf.gz` (32 MB) |

Nơi chép vào:

- Mặc định: `~/.hermes/cache/tinyasr/` (Windows: `%LOCALAPPDATA%\hermes\cache\tinyasr\`). Chưa có thư mục thì tạo mới.
- Thư mục khác: đặt `stt.tinyasr.model_path`, bằng `cli config set stt.tinyasr.model_path "D:\models\tinyasr"`, hoặc trong Desktop ở Settings → Voice → Speech to text → **TinyASR Model Folder**.

Chép xong dùng được ngay, không cần khởi động lại. Thiếu file thì Hermes báo tên file và thư mục cần chép.

**Đổi tiếng Việt / tiếng Anh:**

- Desktop: bấm nút **VI** / **EN** cạnh micro, hoặc trên thanh Voice Chat đang mở.
- CLI: `/voice vi` hoặc `/voice en`.

Ngôn ngữ mới áp dụng từ câu nói kế tiếp và được lưu lại (`stt.language`).

- **Câu tiếng Việt chen từ tiếng Anh:** cứ để **VI**, rồi ghi các từ hay dùng vào Settings → Voice → Speech to text → **Words to Listen For** (hoặc `cli config set stt.prompt "deploy, dashboard, NocoBase"`), Hermes sẽ nhận đúng các từ này nhiều hơn. Nói cả câu tiếng Anh thì chuyển sang **EN**, vì model tiếng Việt nhận kém hoặc bỏ mất.
- **Máy hỗ trợ:** Windows và Linux 64-bit (x64). Máy Mac và máy ARM chưa có thư viện TinyASR, cần chọn bộ máy khác.
- **Đọc trả lời thành tiếng** vẫn mặc định dùng Edge TTS qua mạng.

Hai bộ máy khác cũng chạy tại máy, nhưng phải tự chép model vào thư mục dữ liệu của Hermes (`~/.hermes`) và đổi `stt.provider` thành `local`:

| Bộ máy | Chép vào |
|---|---|
| faster-whisper | `cache/whisper/<cỡ>/` (ví dụ `cache/whisper/base/`), gồm `model.bin`, `config.json`, `tokenizer.json`, `vocabulary.txt` |
| whisper.cpp | `cache/whisper.cpp/`, gồm `ggml-base.bin` và `ggml-silero-v6.2.0.bin` |

Thiếu file thì Hermes báo rõ cần file nào, đặt ở đâu.

## Phát triển

Thư mục này là repo https://github.com/OrgGem/rpa-hermes-kit, và là submodule `desktop-kit` của `hermes-agent`:

```bash
git clone --recurse-submodules https://github.com/OrgGem/hermes-agent
cd hermes-agent/desktop-kit && git switch main   # commit và push ở đây
cd .. && git add desktop-kit                     # repo cha ghi nhận commit mới của kit
```

`app/` là source Hermes đã bỏ test, tài liệu và cấu hình CI; [app/README.md](app/README.md) giải thích từng thư mục. Tạo file zip để phát hành: `./make-zip.sh`.
