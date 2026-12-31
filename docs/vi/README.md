<div align="center">

<img src="../../.github/assets/logo.png" width="96" height="96" alt="Logo Công cụ dịch trò chơi Ren'Py">

# Công cụ dịch trò chơi Ren'Py

**Không gian làm việc AI trọn gói để bản địa hóa visual novel**
<br>
<sub>Từ nhập và tự động giải nén trò chơi, dịch trau chuốt theo ngữ cảnh hồ sơ nhân vật, kế thừa bản dịch khi cập nhật phiên bản, đến tự sửa lỗi biên dịch và đóng gói bằng một cú nhấp</sub>

<br>

[![Phiên bản mới nhất](https://img.shields.io/github/v/release/yschdxm/renpy-translator?style=flat-square&color=2563eb&label=Phi%C3%AAn%20b%E1%BA%A3n%20m%E1%BB%9Bi%20nh%E1%BA%A5t)](https://github.com/yschdxm/renpy-translator/releases)
[![Tổng lượt tải xuống](https://img.shields.io/github/downloads/yschdxm/renpy-translator/total?style=flat-square&color=334155&label=T%E1%BB%95ng%20l%C6%B0%E1%BB%A3t%20t%E1%BA%A3i%20xu%E1%BB%91ng)](https://github.com/yschdxm/renpy-translator/releases)
[![Nền tảng hỗ trợ](https://img.shields.io/badge/N%E1%BB%81n%20t%E1%BA%A3ng%20h%E1%BB%97%20tr%E1%BB%A3-Windows%20%7C%20macOS%20%7C%20Linux-334155?style=flat-square)](https://github.com/yschdxm/renpy-translator/releases)
[![Engine Ren'Py](https://img.shields.io/badge/Ren'Py-7.x%20%7C%208.x-334155?style=flat-square)](https://www.renpy.org/)
[![License: MIT](https://img.shields.io/badge/License-MIT-334155?style=flat-square)](../../LICENSE)
[![Afdian](https://img.shields.io/badge/Afdian-%E1%BB%A6ng%20h%E1%BB%99%20ph%C3%A1t%20tri%E1%BB%83n-784bd1?style=flat-square&logo=afdian&logoColor=white)](https://ifdian.net/a/yschdxm)
[![Patreon](https://img.shields.io/badge/Patreon-FF424D?style=flat-square&logo=patreon&logoColor=white)](https://www.patreon.com/c/yschdxm)

<br>

[Các vấn đề cần giải quyết](#vì-sao-cần-công-cụ-này) · [Tính năng cốt lõi](#tổng-quan-tính-năng-cốt-lõi) · [Quy trình bản địa hóa](#bản-địa-hóa-qua-năm-bước) · [Tải nhanh](#bắt-đầu-nhanh) · [Hướng dẫn sử dụng đầy đủ](guide.md) · [Phát triển và kiến trúc](#phát-triển-và-kiến-trúc-kỹ-thuật) · [Ủng hộ phát triển](#-ủng-hộ-phát-triển)

<br>

[简体中文](../../README.md) · [English](../en/README.md) · [繁體中文](../zh-Hant/README.md) · [日本語](../ja/README.md) · [한국어](../ko/README.md) · [Español](../es/README.md) · [Français](../fr/README.md) · [Deutsch](../de/README.md) · [Italiano](../it/README.md) · [Português](../pt/README.md) · [Nederlands](../nl/README.md)

[Svenska](../sv/README.md) · [Dansk](../da/README.md) · [Norsk](../no/README.md) · [Suomi](../fi/README.md) · [Polski](../pl/README.md) · [Čeština](../cs/README.md) · [Română](../ro/README.md) · [Magyar](../hu/README.md) · [Türkçe](../tr/README.md) · [Ελληνικά](../el/README.md)

[Русский](../ru/README.md) · [Українська](../uk/README.md) · [Български](../bg/README.md) · [Српски](../sr/README.md) · [العربية](../ar/README.md) · [فارسی](../fa/README.md) · [עברית](../he/README.md) · [اردو](../ur/README.md) · [हिन्दी](../hi/README.md) · [বাংলা](../bn/README.md)

[मराठी](../mr/README.md) · [தமிழ்](../ta/README.md) · [తెలుగు](../te/README.md) · [Tiếng Việt](../vi/README.md) · [Bahasa Indonesia](../id/README.md) · [Bahasa Melayu](../ms/README.md) · [Filipino](../fil/README.md) · [ไทย](../th/README.md) · [ខ្មែរ](../km/README.md) · [မြန်မာ](../my/README.md)

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="../../.github/assets/hero-showcase-dark.webp">
  <source media="(prefers-color-scheme: light)" srcset="../../.github/assets/hero-showcase.webp">
  <img src="../../.github/assets/hero-showcase.webp" alt="Hoạt ảnh trình diễn mở đầu của Công cụ dịch trò chơi Ren'Py" width="100%">
</picture>

</div>

**Nhập**　PC ZIP · macOS .app ZIP · Android APK (+ OBB / Split APK / RPA) · XAPK · APKS · ZIP (ZIP / APK + RPA)

**Xuất**　PC ZIP (Windows + Linux) · macOS .app ZIP · Android APK (Thử nghiệm)

Giải nén toàn bộ tệp ZIP Android và cài APK theo README.txt. Khi mở lần đầu, hãy chọn thư mục hoặc chọn tất cả các tệp .rtdata cùng lúc. Hướng dẫn cài đặt và lời nhắc chọn các phần trong ứng dụng dùng ngôn ngữ đích của dự án. Trình chọn tệp hệ thống dùng ngôn ngữ của thiết bị.

- **ZIP giữ cấu trúc gốc**　Nếu thành công, tệp trùng tên sẽ bị thay thế.
- **Đóng gói theo nền tảng**　Giữ riêng các gói theo đợt và nền tảng.

<br>

## Vì sao cần công cụ này

Khi bản địa hóa visual novel Ren'Py theo cách truyền thống, 80% công sức thường đổ vào **lỗi giải nén, bản dịch máy làm mất nhập vai, làm lại khi cập nhật phiên bản và trò chơi văng khi xuất**. Công cụ được thiết kế lại để giải quyết các vướng mắc thực tế trong toàn bộ quy trình bản địa hóa.

| Ác mộng khi bản địa hóa Ren'Py theo cách truyền thống | Giải pháp của Công cụ dịch trò chơi Ren'Py |
| :--- | :--- |
| **Rắc rối về giải nén và môi trường**<br>Gói `.rpa`, tệp `.rpyc` không có mã nguồn, phiên bản SDK Ren'Py 7.x / 8.x không khớp | **Tạo dự án bằng một cú nhấp khi chọn thư mục hoặc kéo thả tệp zip**. Tự nhận diện phiên bản engine, ưu tiên tải SDK phù hợp, tự giải nén và dịch ngược, sẵn sàng sử dụng ngay. |
| **Bản dịch máy thiếu nhất quán, làm mất nhập vai**<br>Tên người dịch tùy tiện, danh từ riêng thay đổi lung tung, nhân vật nào cũng nói cùng một giọng | **AI dịch trau chuốt theo ngữ cảnh**. Một lần gọi vừa dịch tên vừa lập hồ sơ tính cách và cách nói của nhân vật. Thuật ngữ tự động được đưa vào bảng thuật ngữ và chèn đúng theo từng lô để tiết kiệm Token. |
| **Sót bản dịch và engine sập khi xuất**<br>Nút không được bọc bằng `_()` trong mã nguồn bị bỏ sót, dấu `%` chưa thoát gây lỗi, phông chữ tiếng Anh viết cứng hiển thị ô vuông | **Quét văn bản nhúng, tự sửa lỗi biên dịch và đóng gói**. Quét cục bộ văn bản nhúng trong mã nguồn, tùy chọn rà soát bằng AI, tự thoát dấu `%` trần và thay phông chữ bản dịch. Khi xuất, dùng SDK để kiểm tra và thử tự sửa lỗi biên dịch. |
| **Trò chơi vừa cập nhật là công dịch đổ sông đổ biển**<br>Khi tác giả ra bản mới, hàng chục nghìn câu đã dịch rất khó chuyển sang và căn khớp. | **Nâng cấp tại chỗ bằng một cú nhấp vào «Cập nhật phiên bản»**. Kế thừa bản dịch hiện có theo nguyên văn khớp chính xác. Câu sửa nhẹ được điền trước theo đối sánh gần đúng và đưa vào bảng rà soát. Nếu nâng cấp thất bại hoặc bị hủy, tự động quay về bản cũ. |
| **Dịch hàng vạn câu theo lô tốn công, đóng cửa sổ là ngắt**<br>Đóng giao diện thì tác vụ bị gián đoạn, không ai canh giá API giảm một nửa lúc nửa đêm, khó giao việc cho trợ lý AI. | **Ba giao diện chạy thường trực, có tác vụ theo lịch và kết nối MCP trực tiếp**. Khay hệ thống, cửa sổ desktop và WebUI chạy độc lập với dịch vụ nền. Có thể lên lịch dịch theo lô qua nửa đêm và kết nối Claude Code / Cursor để thao tác trực tiếp. |

---

## Tổng quan tính năng cốt lõi

Khi tạo dự án, bạn có thể chọn một trong 41 ngôn ngữ đích, gồm tiếng Trung giản thể và phồn thể. Mỗi dự án có một ngôn ngữ đích cố định. Bạn có thể tạo nhiều bản dịch riêng cho cùng một trò chơi từ bản sao lưu trò chơi gốc. Ngôn ngữ giao diện có thể theo hệ thống hoặc được chọn thủ công. Lời nhắc tải các quy tắc tương ứng với ngôn ngữ giao diện và ngôn ngữ đích của dự án. Khi dùng mẫu tùy chỉnh cũ lần đầu, bạn có thể kiểm tra rồi giữ lại.

<div align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="../../.github/assets/bento-features-dark.png">
    <source media="(prefers-color-scheme: light)" srcset="../../.github/assets/bento-features.png">
    <img src="../../.github/assets/bento-features.png" alt="Tổng quan năm tính năng cốt lõi" width="100%">
  </picture>
</div>

<br>

### Sơ đồ nhánh cốt truyện và sơ đồ quan hệ nhân vật (tính năng thử nghiệm)

Bên cạnh quy trình dịch và xuất chính, công cụ còn có hai chế độ trực quan hóa hỗ trợ visual novel quy mô lớn.

- **Sơ đồ nhánh cốt truyện**. Phân tích tĩnh kịch bản trò chơi, gồm lựa chọn trong menu, bước nhảy, lời gọi và khôi phục tĩnh các bước nhảy động. AI tóm tắt từng cảnh. Thẻ cảnh có ảnh thu nhỏ và màu theo tiến độ dịch (`xanh lá=đã dịch hết` / `vàng=đã dịch một phần` / `xám=chưa dịch`). Có thể chuyển đến đoạn kết, tự mở đường dẫn có kết quả tìm kiếm, lọc theo tệp và cập nhật gia tăng.
- **Sơ đồ quan hệ nhân vật**. AI đọc toàn bộ lời thoại để suy ra phe và mạng lưới quan hệ. Có thể lọc theo phe, bật/tắt đường nối biểu thị cùng xuất hiện và tự thêm, xóa, sửa. Khi AI tính lại, quan hệ đã chỉnh thủ công được giữ lại. Thẻ nhân vật hiển thị ảnh đại diện từ sprite và danh sách quan hệ.
- **Kết xuất bằng engine (thử nghiệm)**. Mặc định Pillow ghép ảnh thu nhỏ và sprite. Bật chế độ này sẽ chạy mã trò chơi, vì vậy chỉ dùng với trò chơi đáng tin cậy. Chương trình dùng engine Ren'Py của chính trò chơi để phát lại và kết xuất trong sandbox, hỗ trợ hoạt ảnh ATL thật, sprite nhiều lớp layeredimage và CG.

> [!WARNING]
> **Lưu ý về tính năng thử nghiệm**. Sơ đồ nhánh cốt truyện dựa trên phân tích tĩnh kịch bản và tóm tắt của AI. Sơ đồ quan hệ do AI suy luận từ lời thoại. **Các sơ đồ chưa được xác minh đầy đủ và có thể không khớp hoàn toàn với cốt truyện hoặc quan hệ nhân vật thực tế**. Chúng chỉ dùng để tham khảo và không ảnh hưởng đến quy trình dịch và xuất chính.
> «Kết xuất bằng engine» là tính năng đặc biệt thử nghiệm. Trò chơi tùy biến sâu khâu khởi tạo có thể kết xuất lỗi hoặc thiếu. Nếu thất bại, chương trình báo lỗi rõ ràng và không tự chuyển chế độ ngầm. Bạn có thể tắt bất cứ lúc nào để quay lại ghép ảnh bằng Pillow.

<details>
<summary><b>📋 Mở danh sách đầy đủ các tính năng (quản lý dự án / tinh chỉnh bản dịch / mô hình AI / chẩn đoán tác vụ)</b></summary>

<br>

- **Quản lý dự án**
  - Từ thư viện dự án trên Trang chủ, bạn có thể mở nhiều dự án cùng lúc và làm việc với từng dự án trên một thẻ riêng.
  - Theo mặc định, các dự án dùng mô hình chung. Bạn có thể chọn cấu hình khác trong mục “Chế độ dịch” của dự án. Nếu xóa cấu hình đó, hãy chọn lại trước khi gửi yêu cầu mới.
  - Kéo thẻ dự án vào thanh thẻ của cửa sổ khác để chuyển thẻ sang đó. Cửa sổ phụ tự động đóng khi bạn chuyển hoặc đóng thẻ cuối cùng. Bạn cũng có thể kéo thẻ ra ngoài để mở cửa sổ mới. Bản nháp cục bộ được lưu tự động. Chọn Lưu để áp dụng thay đổi vào dự án.
  - Trước khi cập nhật, đổi tên hoặc xóa dự án, hãy lưu các thay đổi và đóng thẻ của dự án đó.
  - Tạo dự án bằng một cú nhấp từ thư mục trò chơi hoặc gói zip, tự giải nén `.rpa` và dịch ngược `.rpyc` (chỉ trò chơi rpyc-only cần `unrpyc`)
  - Tự nhận diện hai dòng engine Ren'Py 8.x / 7.x và khớp chính xác SDK. Tự tải khi thiếu. Nếu không có đúng phiên bản, dùng SDK cùng phiên bản chính và ghi rõ trong nhật ký.
  - Tự phát hiện bản dịch sang ngôn ngữ đích đi kèm trò chơi và mở hộp thoại chọn cách xử lý để tránh nhập trùng với mẫu SDK
  - Xuất và nhập toàn bộ gói dự án. Tái sử dụng bản dịch giữa các dự án cùng ngôn ngữ đích bằng cách khớp văn bản gốc và so sánh từng trường hợp xung đột.
- **Dịch tên và phân tích nhân vật**
  - Tự trích xuất định nghĩa nhân vật, gồm `DynamicCharacter` và chỗ giữ chỗ cho tên người chơi có thể đổi
  - Khi nhận diện được tên mặc định dùng lúc để trống, trò chơi chỉ dịch tên đó và giữ nguyên tên người chơi tự nhập.
  - Một lần gọi AI vừa dịch tên vừa phân tích tính cách, cách nói và đề xuất cách dịch. Lời thoại quá dài được tách tự động, kích thước lô được tính theo cửa sổ ngữ cảnh của mô hình.
- **Dịch trau chuốt và hiệu đính chuỗi giao diện / hội thoại**
  - Tìm kiếm, lọc trạng thái (tất cả / chưa dịch / đã dịch / thất bại), phân trang, sắp xếp và lọc theo nhân vật
  - Tinh chỉnh trong trình sửa nhiều dòng, xem trước phạm vi lọc và thay thế hàng loạt, xóa nhanh bản dịch của nhiều mục đã chọn hoặc ngay trên từng dòng để đưa mục về trạng thái chưa dịch
  - Các phạm vi dịch gồm một mục, các mục đã đánh dấu, trang hiện tại, toàn bộ mục chưa dịch, kết quả lọc hiện tại hoặc nhân vật cụ thể. Xác nhận trước khi chạy và có thể dừng bất cứ lúc nào.
  - Chuyển nhanh giữa ba chế độ dịch (chuyên sâu đầy đủ / nhẹ với thuật ngữ, tên và đề xuất / thuần theo lô) cùng 5 công tắc ngữ cảnh chi tiết
  - Có thể tự viết hướng dẫn văn phong hoặc để AI tạo từ mẫu lời thoại. Bảng thuật ngữ cho phép thêm, xóa, sửa trực quan, xem nguồn trích xuất và lọc theo cách thêm.
  - Khi trích xuất văn bản nhúng, bạn có thể truy vết các đoạn văn bản cố định được chuyển đến giao diện để hiển thị. Xem ngữ cảnh trong mã nguồn và xác nhận các mục cần thêm vào bảng dịch.
- **Xuất trò chơi**
  - Điền bản dịch hội thoại và chuỗi giao diện bằng một cú nhấp, ghi khối ghi đè tên nhân vật `translate python`, chèn phông chữ bản dịch (gồm `font_replacement_map`) và thêm lối mở bộ chọn ngôn ngữ
  - Tự xử lý các vướng mắc định dạng `%` của Ren'Py (thoát dấu `%` trần, giữ nguyên `strftime`/`%(name)s`)
  - Tự xóa các tệp `.rpy` tạo khi dịch ngược để gói thành phẩm chạy bytecode gốc của trò chơi. Với dự án cũ không có bản sao lưu bytecode gốc, gói xuất chứa bytecode do SDK biên dịch lại. Trang xuất và nhật ký tác vụ sẽ báo trường hợp này.
- **Cấu hình mô hình AI**
  - Hỗ trợ API tương thích OpenAI và các giao thức như Anthropic Messages (DeepSeek, GPT, Claude, OpenRouter, OpenCode Go, v.v.). Chuyển cấu hình bất cứ lúc nào, áp dụng ngay mà không gián đoạn tác vụ đang chạy. Có chức năng «Kiểm tra kết nối».
  - Ba trạng thái cho chế độ suy luận (theo mặc định / bật / tắt), tương thích các tham số thinking cùng định dạng của DeepSeek V4, GLM, Doubao, v.v. Bỏ trống nhiệt độ để không gửi tham số này.
  - OpenCode Go (`opencode.ai`) tự chèn tiêu đề phiên `x-opencode-session` ổn định
  - Bạn có thể đổi chủ đề trên thanh thẻ. Trong Tùy chọn có các mục Giới thiệu và Kiểm tra cập nhật. Ứng dụng kiểm tra cập nhật trên GitHub Releases theo yêu cầu hoặc tự động chạy ngầm khi khởi động.
- **Hệ thống tác vụ và chẩn đoán**
  - Tác vụ dài chạy và lưu trạng thái ở nền, có nhật ký SSE thời gian thực và huy hiệu đang chạy. Khi làm mới hoặc khởi động lại, ứng dụng tự kết nối lại và phát lại sự kiện.
  - Mở Trung tâm tác vụ từ thanh bên của Trang chủ. Trong dự án, hãy mở Trung tâm tác vụ từ thanh trên cùng. Thanh bên của dự án không có mục này. Các tác vụ nền vẫn tiếp tục khi bạn quay lại Trang chủ hoặc đóng thẻ dự án.
  - Nhật ký dưới thanh tiến trình hiển thị các giai đoạn, lô và kết quả kèm thời gian. Ứng dụng từ chối cả tác vụ mới lẫn chỉnh sửa thông thường nếu có xung đột với tác vụ đang chạy. Trong lúc mô hình dịch, bạn vẫn có thể lưu bản dịch thủ công. Các thao tác gây mất dữ liệu như xóa hàng loạt bản dịch liên quan sẽ bị chặn. Hãy thử lại khi tác vụ hiện tại kết thúc.
  - Bạn có thể lên lịch cho 15 loại tác vụ. Tính năng tự động quét văn bản nhúng chỉ dùng quy tắc cục bộ, không gọi mô hình và không cần xác nhận. Tác vụ kiểm tra chỉ áp dụng cho bản sao lưu trò chơi gốc đã liên kết với dự án đích.
  - Tác vụ tương tác có thể tạm dừng chờ xác nhận thủ công, chẳng hạn khi phát hiện bản dịch có sẵn hoặc cần rà soát văn bản nhúng. Hộp thoại tự mở lại khi làm mới trang.
  - Có thể chọn **Dừng sau khi hoàn tất lô hiện tại** để chờ và lưu kết quả của các yêu cầu đã gửi, hoặc **Dừng ngay** để ngắt yêu cầu. Nhà cung cấp vẫn có thể tính phí cho yêu cầu đã gửi. Khi thử lại, ứng dụng chỉ xử lý các mục chưa hoàn tất trong phạm vi xác định được của tác vụ gốc.
  - Khi dịch hàng loạt hội thoại hoặc văn bản giao diện, ứng dụng tự động thử lại nếu luồng phản hồi bị ngắt. Mỗi yêu cầu được thử tối đa 3 lần kể cả lần đầu và có thể bị tính phí nhiều lần. Tác vụ dừng nếu hết thời gian chờ phần đầu hoặc phần tiếp theo của phản hồi.
  - Trang thống kê sử dụng hiển thị xu hướng theo mô hình, loại Token và dự án, hỗ trợ định giá theo khung giờ và tính lại chi phí lịch sử. Có thể xem chi tiết trong nhật ký yêu cầu. Nhật ký ứng dụng lọc được theo từ khóa, mức độ và mô-đun, mặc định giữ 30 ngày.
  - **Trang chủ → Cài đặt → Thống kê mức sử dụng → Hạn mức và ngân sách · Chỉ truy cập cục bộ** Cảnh báo ngân sách chỉ nhắc nhở. Ngân sách nghiêm ngặt chặn yêu cầu nếu không đủ số dư, thiếu đơn giá hoặc chưa xác minh mức phí tối đa.

</details>

---

## Bản địa hóa qua năm bước

<div align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="../../.github/assets/workflow-pipeline-dark.png">
    <source media="(prefers-color-scheme: light)" srcset="../../.github/assets/workflow-pipeline.png">
    <img src="../../.github/assets/workflow-pipeline.png" alt="Quy trình bản địa hóa tự động hoàn toàn trong năm bước" width="100%">
  </picture>
</div>

<br>

> [!TIP]
> Để xem hướng dẫn giao diện, cách tinh chỉnh tham số, quy trình rà soát văn bản nhúng và cấu hình ứng dụng khách MCP, hãy đọc bản đầy đủ có hình minh họa [**Hướng dẫn sử dụng**](guide.md).

---

## Bắt đầu nhanh

### 1. Tải xuống và cài đặt

Đến [**trang Releases**](https://github.com/yschdxm/renpy-translator/releases) để tải bộ cài hoặc bản portable cho hệ điều hành tương ứng.

| Nền tảng | Định dạng đề xuất | Mô tả |
| :--- | :--- | :--- |
| **Windows** | `*-setup-*-windows.exe` / `*-portable.zip` | Bộ cài không cần quyền quản trị và đã tích hợp môi trường dịch ngược. Bản portable dùng được ngay sau khi giải nén. |
| **macOS** | `*.dmg` | Gói `.app` gốc (kiến trúc tùy thuộc gói phát hành) |
| **Linux** | `.deb` / `.rpm` / `.AppImage` / `.tar.gz` | Có hai kiến trúc `x86_64` và `ARM64` |

### 2. Bắt đầu trong ba bước

Trên Trang chủ, bạn có thể quản lý dự án, cấu hình mô hình, xem thống kê mức sử dụng và nhật ký ứng dụng.

1. **Khởi động ứng dụng**. Sau khi chạy, ứng dụng thường trực trong khay hệ thống. Nhấp phải biểu tượng khay để chọn **Mở giao diện**, **Mở trong trình duyệt** hoặc **Dừng dịch vụ** bất cứ lúc nào. Địa chỉ WebUI mặc định là `http://localhost:7861`. **Tùy chọn → Dịch vụ LAN** · Mặc định tắt. Sau khi bật, kết nối qua HTTPS.
   Theo mặc định, dịch vụ cục bộ thử cổng 7861 trước, còn dịch vụ LAN thử cổng 7862 trước. Nếu cổng ưu tiên đang được dùng hoặc được hệ thống dành riêng, dịch vụ sẽ tự động chọn một cổng trống và hiển thị cả địa chỉ ưu tiên lẫn địa chỉ thực tế. Các thiết lập vẫn giữ nguyên. Lần khởi động tiếp theo, dịch vụ sẽ thử lại cổng ưu tiên trước.
   Xem địa chỉ HTTPS hiện tại trong phần cài đặt dịch vụ LAN. MCP dùng cổng mà dịch vụ cục bộ đang thực sự sử dụng. Nếu địa chỉ thay đổi, hãy sao chép URL mới của MCP bằng một lần nhấp trong phần cài đặt rồi cập nhật URL trong các ứng dụng khách bên ngoài.
2. **Cấu hình mô hình AI**. Vào «Cấu hình mô hình» để thêm nhà cung cấp hoặc API tương thích OpenAI tùy chỉnh (DeepSeek, Claude, GPT, OpenRouter, OpenCode Go, v.v.). Kiểm tra cửa sổ ngữ cảnh và độ dài đầu ra tối đa, nhấp «Kiểm tra kết nối», rồi lưu và kích hoạt.
3. **Nhập trò chơi và bắt đầu dịch**. Trong «Quản lý dự án», chọn thư mục trò chơi, kéo thả gói `.zip` hoặc dùng bản sao lưu trò chơi gốc, rồi chọn ngôn ngữ đích. Khi tạo dự án, công cụ tải Ren'Py SDK phù hợp nếu cần. Bạn cũng có thể tải thủ công trước trong «Cấu hình đường dẫn».

<details>
<summary><b>📁 Di chuyển thư mục dữ liệu và các thành phần cần thiết để dịch ngược trò chơi chỉ có rpyc</b></summary>

<br>

#### Thư mục dữ liệu
- **Bản portable**. Nếu chưa đặt đường dẫn tùy chỉnh và thư mục có quyền ghi, dữ liệu mặc định nằm cùng thư mục với tệp thực thi. Trước khi nâng cấp, hãy kiểm tra đường dẫn thực tế, thoát dịch vụ và lưu riêng một bản sao lưu đầy đủ.
- **Bản cài đặt**. Trình cài đặt Windows mặc định dùng `%LOCALAPPDATA%\renpy-translator`. Có thể đổi trong trình cài đặt hoặc trong «Cấu hình đường dẫn → Thư mục dữ liệu». Trước khi di chuyển bằng ứng dụng, lưu bản sao lưu bên ngoài thư mục cũ, thư mục mới và thư mục cài đặt. Chạy lại bộ cài sẽ tự nhận diện phiên bản hiện có và hỗ trợ **cập nhật tại chỗ theo đường dẫn cũ** (dùng lại thư mục dữ liệu) hoặc cài mới. Bạn có thể chọn ngôn ngữ cài đặt. Lần đầu, mặc định là ngôn ngữ hiển thị của Windows hoặc tiếng Anh nếu không hỗ trợ ngôn ngữ đó. Khi cập nhật, trình cài đặt đề xuất lựa chọn trước đó. Trình gỡ cài đặt dùng ngôn ngữ cài đặt. Trên Windows, quá trình gỡ cài đặt mặc định giữ lại dữ liệu. Ở chế độ tương tác, bạn có thể xác nhận xóa dữ liệu ứng dụng trong thư mục hiển thị, bao gồm các dự án và bản sao lưu cục bộ. Chế độ gỡ cài đặt im lặng luôn giữ lại dữ liệu.

#### Thành phần dịch ngược (chỉ cần cho trò chơi chỉ có rpyc, thiếu mã nguồn — rpyc-only)
- Bộ cài Windows và ZIP portable đều đi kèm `unrpyc` và `python-embed`. Chúng chỉ được gọi khi phát hiện `.rpyc` không có mã nguồn tương ứng.
- Trong môi trường phát triển hoặc bản Windows portable cũ thiếu thành phần, tải mã nguồn [unrpyc v2.0.4](https://github.com/CensoredUsername/unrpyc/releases/tag/v2.0.4), giải nén và đổi tên thành `tools/unrpyc/`. Môi trường chạy đã đóng gói còn cần giải nén [python-3.12-embed-amd64.zip](https://www.python.org/ftp/python/3.12.10/python-3.12.10-embed-amd64.zip) vào `tools/python-embed/`. Nếu chưa cấu hình mà gặp trò chơi chỉ có rpyc, công cụ sẽ hướng dẫn cài đặt rõ ràng trong lúc tạo dự án.

</details>

---

## Phát triển và kiến trúc kỹ thuật

Trước khi đóng góp, hãy đọc [Hướng dẫn bắt đầu phát triển](../../CONTRIBUTING.md). Tài liệu trình bày cách khởi chạy cách ly, vai trò các thư mục, [frontend và UI](../../contributing/ui.md), [ma trận kiểm thử](../../contributing/testing.md) và [quy trình commit và phát hành](../../contributing/delivery.md).

**Công nghệ sử dụng.** Backend `FastAPI + SSE + SQLite (Python 3.12)`, frontend `Vue 3 + TypeScript + Naive UI + Pinia`, ba giao diện dựa trên `pywebview + pystray` (khay hệ thống / cửa sổ desktop / WebUI trên trình duyệt).

<details>
<summary><b>🛠️ Chạy từ mã nguồn và kiểm thử</b></summary>

<br>

```bash
git clone https://github.com/yschdxm/renpy-translator.git
cd renpy-translator
uv sync
cd web && npm ci && npm run build && cd ..
uv run python run.py
```

**Chế độ chạy** (WebUI mặc định ở `http://localhost:7861`, có thể đổi qua biến môi trường `PORT`. Sau khi sửa frontend, vào `web/` và chạy lại `npm run build`).

```bash
uv run python run.py              # Chế độ khay (mặc định, tự mở giao diện và hiện bảng điều khiển nhật ký khi phát triển)
uv run python run.py --mode gui   # Chỉ cửa sổ desktop (đóng cửa sổ sẽ thoát giao diện, dịch vụ vẫn chạy nền)
uv run python run.py --mode web   # Chỉ mở trình duyệt
uv run python run.py --mode server # Chạy dịch vụ ở tiền cảnh (để gỡ lỗi)
uv run python run.py --mode stop  # Dừng dịch vụ nền
```

**Chạy kiểm thử**:

```bash
uv run --locked python -m pytest -q
npm --prefix web run test:coverage
npm --prefix web run build
uv run --locked python scripts/smoke.py --layout
```

</details>

<details>
<summary><b>📦 Đóng gói đa nền tảng và phát hành bằng CI</b></summary>

<br>

PyInstaller không hỗ trợ biên dịch chéo. GitHub Actions (`.github/workflows/build.yml`) tự dựng theo ma trận nền tảng khi đẩy thẻ `v*` hoặc kích hoạt thủ công:

```text
renpy-translator-setup-<ver>-windows.exe          Bộ cài Windows (Inno Setup)
renpy-translator-<ver>-windows-portable.zip       Windows không cần cài đặt
renpy-translator-<ver>-macos.dmg                  macOS (gói .app, kiến trúc tùy thuộc gói phát hành)
renpy-translator-<ver>-linux-amd64.deb            Debian / Ubuntu（x86_64）
renpy-translator-<ver>-linux-arm64.deb            Debian / Ubuntu（ARM64）
renpy-translator-<ver>-linux-amd64.rpm            Fedora / RHEL / openSUSE（x86_64）
renpy-translator-<ver>-linux-arm64.rpm            Fedora / RHEL / openSUSE（ARM64）
renpy-translator-<ver>-linux-x86_64.AppImage      Linux phổ dụng không cần cài đặt (x86_64)
renpy-translator-<ver>-linux-aarch64.AppImage     Linux phổ dụng không cần cài đặt (ARM64)
renpy-translator-<ver>-linux-amd64.tar.gz         Linux portable (x86_64)
renpy-translator-<ver>-linux-arm64.tar.gz         Linux portable (ARM64)
```

> Số phiên bản tự lấy từ thẻ (ví dụ đẩy `v0.3.0` → `0.3.0`). Bản dựng thử kích hoạt thủ công dùng `dev` làm giá trị giữ chỗ.

**Dựng bản cài cục bộ (Windows)**

Chuẩn bị `staging/tools/unrpyc` và `staging/tools/python-embed` trong không gian dựng sạch. Không đóng gói trong thư mục portable đã chứa dự án người dùng, cấu hình hoặc nhật ký. Tạo bộ cài trước rồi thêm các thành phần dịch ngược vào ZIP portable. Xem [quy trình dựng](../../.github/workflows/build.yml) để biết cách chuẩn bị toàn bộ thành phần phụ thuộc và các bước đa nền tảng.

```powershell
npm --prefix web run build
uv run --locked python installer/make_icon.py
uv run --locked python -m PyInstaller renpy-translator.spec
ISCC.exe installer\renpy-translator.iss
Copy-Item -LiteralPath staging\tools -Destination dist\renpy-translator\tools -Recurse -ErrorAction Stop
Compress-Archive -Path dist\renpy-translator -DestinationPath dist\renpy-translator-dev-windows-portable.zip
uv run --locked python scripts/smoke.py --portable-zip dist/renpy-translator-dev-windows-portable.zip --layout
```

**Thành phần phụ thuộc của cửa sổ desktop Linux**. `python3-gi gir1.2-webkit2-4.1 gir1.2-appindicator3-0.1` (gói `.deb` / `.rpm` khai báo để tự cài đặt. Nếu thiếu thành phần desktop, có thể dùng dịch vụ tiền cảnh và trình duyệt).

</details>

<details>
<summary><b>🏗️ Thiết kế cốt lõi, cây thư mục dự án và cấu trúc bảng cơ sở dữ liệu</b></summary>

<br>

#### Thiết kế cốt lõi
- **Tách frontend và backend** · FastAPI REST + SSE. Mỗi cửa sổ dùng một kết nối SSE để hiển thị tiến độ và phản hồi của mô hình theo thời gian thực. Khi kết nối lại, ứng dụng khôi phục các sự kiện đã lưu mà không gửi lại yêu cầu đến mô hình.
- **Thường trực trong khay**. Dịch vụ, cửa sổ desktop và trình duyệt là các tiến trình độc lập. Tác vụ nền vẫn chạy khi đóng mọi giao diện.
- **Lưu trạng thái tác vụ**. Tác vụ và luồng sự kiện được ghi vào `data/app.db`. Khi làm mới và kết nối lại, sự kiện tự phát lại. Các tác vụ xung đột không thể chạy cùng lúc. Trạng thái hủy được chuẩn hóa (`cancelled` không bị đánh dấu nhầm thành `failed`).
- **Cách ly SQLite**. Mỗi dự án có `project.db` riêng. Chế độ WAL và khóa tái nhập của từng đối tượng cơ sở dữ liệu tuần tự hóa việc đọc ghi đồng thời. Bản dịch được ghi vào cơ sở dữ liệu theo từng mục.
- **Chẩn đoán lỗi**. Giao diện báo lỗi và nhật ký ứng dụng ghi ngữ cảnh đã loại thông tin nhạy cảm. Có thể xuất gói chẩn đoán khi cần.
- **Xác định thư mục gốc dữ liệu**. Thứ tự ưu tiên của `rt_home` là `RT_HOME` → con trỏ nền tảng → con trỏ cạnh chương trình → thư mục portable ghi được hoặc thư mục dữ liệu nền tảng.

#### Cấu trúc dự án

```text
renpy-translator/
├── run.py                     # Điểm vào thống nhất (tray/gui/web/server/stop)
├── renpy-translator.spec      # Cấu hình đóng gói PyInstaller (có chú thích danh sách tải theo nhu cầu)
├── installer/                 # Tập lệnh Inno / RPM spec / desktop / tạo biểu tượng
├── .github/workflows/         # Bản dựng CI đa nền tảng (smoke test gồm kiểm tra thành phần tải theo nhu cầu qua health/deep)
├── tests/                     # Kiểm thử pytest (tự sửa lỗi khi xuất / thử lại lô / kiểm tra trước khi di chuyển)
├── server/                    # Backend FastAPI
│   ├── app.py / state.py / appdb.py / deps.py / errors.py / version.py
│   ├── jobs/                  # Lịch sử tác vụ, tiến độ, xác nhận, hủy và ngăn xung đột
│   ├── mcp_service/           # Lớp tích hợp MCP (Streamable HTTP @ /mcp + bộ công cụ chọn lọc hoặc đầy đủ)
│   └── api/                   # Tuyến REST (session/projects/texts/names/embedded/export/configs/graph/scheduled/mcp/jobs/logs/system)
├── web/                       # Frontend Vue 3 + Vite + TS + Naive UI
│   └── src/{api,stores,pages,components,composables}/
├── src/                       # Lõi xử lý logic (độc lập với UI)
│   ├── db/                    # Cơ sở dữ liệu dự án (các kho bảng cơ sở, nội dung, nhân vật, thuật ngữ, văn bản nhúng, cập nhật, sơ đồ, v.v.)
│   ├── database.py            # Giao diện công khai của gói db (from db import ProjectDatabase)
│   ├── translator.py          # Giao diện dịch AI (theo lô / từng mục / tên / phân tích)
│   ├── llm_client.py          # Ứng dụng khách tương thích OpenAI (thử lại / phân loại lỗi)
│   ├── prompts.py / prompt_data.py   # Mẫu prompt và dữ liệu tham khảo tĩnh
│   ├── token_budget.py        # Tính ngân sách token tập trung (lô / ngữ cảnh / giới hạn đầu ra)
│   ├── translation_service.py # Điều phối dịch (chia lô / ngữ cảnh / ghi cơ sở dữ liệu)
│   ├── renpy_parser.py / rpa_extractor.py / rpyc_decompiler.py / tl_parser.py
│   ├── flow_parser.py         # Phân tích tĩnh luồng cốt truyện (nhánh / cảnh / khôi phục bước nhảy động, thử nghiệm)
│   ├── scene_builder.py / scene_composer.py   # Dựng sơ đồ cốt truyện / dùng Pillow ghép ảnh thu nhỏ của cảnh
│   ├── render_sandbox.py      # Sandbox kết xuất bằng engine Ren'Py (tính năng đặc biệt thử nghiệm)
│   ├── ai_screener.py         # Rà soát văn bản nhúng bằng AI
│   ├── source_tree.py         # Bộ nhớ đệm cây mã nguồn (tái sử dụng I/O để lọc sơ bộ và đánh giá chi tiết)
│   ├── embedded_strings.py    # Trích xuất và đánh dấu văn bản nhúng
│   ├── rt_home.py             # Xác định thư mục gốc dữ liệu
│   ├── proc_registry.py       # Sổ đăng ký tiến trình con (khi thoát, chấm dứt tập trung các cây tiến trình để tránh tiến trình mồ côi)
│   ├── services/              # Lớp dịch vụ nghiệp vụ (tạo dự án / cập nhật / xuất / tên / văn bản nhúng / sơ đồ cốt truyện / sơ đồ quan hệ + điều phối dùng chung game_pipeline)
│   └── project_manager.py / config_manager.py / logger.py / sdk_manager.py
└── data/  projects/  config/  fonts/  logs/  exports/  tools/  backups/   # Dữ liệu người dùng (không commit)
```

#### Cấu trúc bảng cơ sở dữ liệu

| Bảng | Mô tả |
| :--- | :--- |
| `project_meta` | Siêu dữ liệu dự án (cặp khóa–giá trị) |
| `dialogues` | Bản dịch hội thoại (gồm label chứa lời thoại) |
| `ui_texts` | Bản dịch chuỗi UI |
| `characters` | Thông tin nhân vật (tên + hồ sơ + số lời thoại, khóa chính `id`) |
| `glossary` | Bảng thuật ngữ |
| `embedded_candidates` | Ứng viên văn bản nhúng và kết quả rà soát bằng AI |
| `story_nodes` / `story_edges` | Nút cảnh và cạnh bước nhảy của sơ đồ cốt truyện (thử nghiệm) |
| `story_scenes` / `story_scene_edges` | Thẻ cảnh, ảnh thu nhỏ ứng viên và cảnh tương ứng (thử nghiệm) |
| `char_relations` / `char_avatars` | Quan hệ nhân vật và ảnh đại diện từ sprite (thử nghiệm) |
| `data/app.db: jobs / job_events / settings` | Tác vụ / luồng sự kiện / cài đặt chung |
| `data/app.db: scheduled_tasks / api_log_entries / api_usage_daily` | Tác vụ theo lịch / dấu vết gọi LLM / mức sử dụng hằng ngày |

</details>

---

## Lời cảm ơn, giấy phép và tuyên bố tuân thủ

Dự án phát hành theo **giấy phép MIT** (xem [LICENSE](../../LICENSE)). Xin đặc biệt cảm ơn các dự án mã nguồn mở sau:

- **[Ren'Py](https://github.com/renpy/renpy)** ([trang chính thức](https://www.renpy.org/)). Công cụ dùng SDK của dự án này để tạo mẫu dịch và làm engine chạy trò chơi đã xuất. Chủ yếu theo MIT, với một số thành phần LGPL. Bản quyền thuộc Tom Rothamel và những người đóng góp. Công cụ hướng dẫn người dùng tải SDK từ trang chính thức ngay trong ứng dụng và không phân phối SDK.
- **[unrpyc](https://github.com/CensoredUsername/unrpyc)** là trình dịch ngược `.rpyc` (giấy phép MIT, Copyright © 2012-2024 Yuri K. Schlesner, CensoredUsername, Jackmcbarn). Gói phát hành kèm toàn văn giấy phép tại `tools/unrpyc/LICENSE`.
- **Python Embeddable Package** (giấy phép PSF, `tools/python-embed/LICENSE.txt`) chỉ đi kèm các gói Windows, phục vụ tiến trình con dịch ngược trong môi trường đã đóng gói.

> [!CAUTION]
> **Vui lòng xác nhận trước khi sử dụng**:
> 1. Công cụ này chỉ dành cho **học tập, nghiên cứu và sử dụng cá nhân**. Chỉ dịch tác phẩm trò chơi mà bạn có quyền hợp pháp hoặc được tác giả gốc cho phép rõ ràng. Không dùng để phân phối xâm phạm bản quyền hoặc vì mục đích thương mại.
> 2. Nên sao lưu các tệp trò chơi gốc trước khi dịch và nâng cấp phiên bản.
> 3. Khi sử dụng công cụ, bạn xác nhận đã đọc và đồng ý với toàn bộ tuyên bố miễn trừ trách nhiệm bên dưới và tự chịu trách nhiệm pháp lý cũng như trách nhiệm sử dụng liên quan.

<details>
<summary><b>📜 Mở toàn văn tuyên bố miễn trừ trách nhiệm (9 điều khoản pháp lý đầy đủ)</b></summary>

<br>

#### 1. Mục đích của công cụ
Công cụ này (Công cụ dịch trò chơi Ren'Py) chỉ dành cho **học tập, nghiên cứu và sử dụng cá nhân**. Công cụ được thiết kế để giúp người dùng dịch trò chơi mà **họ có quyền hợp pháp** hoặc **được tác giả gốc cho phép rõ ràng**.

#### 2. Trách nhiệm của người dùng
Người sử dụng công cụ có trách nhiệm:
- **Tuân thủ luật và quy định địa phương**. Bảo đảm việc sử dụng phù hợp với luật và quy định của quốc gia hoặc khu vực nơi bạn sinh sống.
- **Tôn trọng quyền sở hữu trí tuệ**. Chỉ dịch các trò chơi mà bạn có quyền hợp pháp hoặc đã được cấp phép.
- **Xin phép hợp pháp**. Trước khi dịch bất kỳ trò chơi nào, hãy bảo đảm tác giả gốc hoặc chủ sở hữu bản quyền đã cho phép rõ ràng.
- **Chịu trách nhiệm về việc sử dụng**. Người dùng chịu toàn bộ trách nhiệm về mọi hệ quả phát sinh từ việc sử dụng công cụ.

#### 3. Tuân thủ pháp luật
Các quốc gia và khu vực có quy định pháp luật khác nhau về những nội dung sau:
- **Luật bản quyền**. Quyền dịch thuật là một phần của quyền tác giả. Dịch khi chưa được cho phép có thể cấu thành hành vi xâm phạm.
- **Quy định về nội dung**. Mỗi quốc gia có quy định riêng về việc phổ biến nội dung số.
- **Bản quyền số**. DMCA và các luật tương tự đặt ra quy định riêng cho nội dung số.
- **Kiểm soát xuất khẩu**. Một số nội dung có thể chịu hạn chế theo quy định kiểm soát xuất khẩu.

**Người dùng có trách nhiệm tìm hiểu và tuân thủ các luật và quy định có liên quan ở khu vực của mình.**

#### 4. Miễn trừ trách nhiệm của nhà phát triển
Nhà phát triển công cụ:
- **Không sản xuất, lưu trữ hoặc phổ biến** bất kỳ nội dung trò chơi nào
- **Không khuyến khích hoặc ủng hộ bất kỳ hình thức xâm phạm quyền nào**
- **Không chịu bất kỳ trách nhiệm pháp lý nào đối với hành vi sử dụng của người dùng**
- **Không chịu trách nhiệm về bất kỳ tổn thất trực tiếp hoặc gián tiếp nào do sử dụng công cụ**
- **Bảo lưu quyền sửa đổi, cập nhật hoặc ngừng cung cấp công cụ bất cứ lúc nào**

#### 5. Tuyên bố bản quyền
- Bản quyền engine Ren'Py thuộc về [Tom Rothamel](https://www.renpy.org/)
- Đây chỉ là công cụ hỗ trợ dịch và không sở hữu bản quyền của bất kỳ trò chơi nào
- Bản quyền trò chơi sau khi dịch vẫn thuộc về tác giả gốc
- Người dùng phải tôn trọng quyền sở hữu trí tuệ và thành quả lao động của tác giả gốc

#### 6. Hành vi bị cấm
Nghiêm cấm sử dụng công cụ để:
- Dịch trái phép tác phẩm được bảo hộ bản quyền
- Phân phối tác phẩm dịch chưa được cấp phép
- Xâm phạm quyền sở hữu trí tuệ của người khác
- Phổ biến nội dung trái pháp luật
- Thực hiện bất kỳ hành vi trái pháp luật nào

#### 7. Điều khoản miễn trừ trách nhiệm
**Công cụ được cung cấp «nguyên trạng», không kèm bất kỳ bảo đảm rõ ràng hoặc ngụ ý nào. Trong mọi trường hợp, nhà phát triển không chịu trách nhiệm về:**
- Bất kỳ thiệt hại trực tiếp, gián tiếp, ngẫu nhiên, đặc biệt, mang tính trừng phạt hoặc hệ quả nào
- Bất kỳ hậu quả nào phát sinh do vi phạm luật địa phương
- Bất kỳ khiếu nại nào phát sinh do xâm phạm bản quyền

#### 8. Sử dụng đồng nghĩa với đồng ý
Khi sử dụng công cụ, bạn:
- Xác nhận đã đọc, hiểu và đồng ý với mọi điều khoản của tuyên bố miễn trừ trách nhiệm này
- Xác nhận khu vực của bạn cho phép sử dụng công cụ
- Cam kết tuân thủ mọi luật và quy định hiện hành áp dụng

#### 9. Luật áp dụng
Tuyên bố miễn trừ trách nhiệm này được giải thích và thi hành theo luật tại khu vực của nhà phát triển. Mọi tranh chấp cần được giải quyết thông qua thương lượng thiện chí.

*Nhắc lại: Hãy tôn trọng công sức của nhà phát triển trò chơi và ủng hộ trò chơi chính thức. Hãy tuân thủ luật và quy định địa phương, tôn trọng quyền sở hữu trí tuệ. Công cụ chỉ dành cho học tập và nghiên cứu, vui lòng không dùng cho mục đích thương mại.*

</details>

---

## 💝 Ủng hộ phát triển

Công cụ miễn phí và mã nguồn mở. Việc dùng mô hình bên thứ ba có thể phát sinh phí. Nếu công cụ giúp bạn tiết kiệm nhiều thời gian bản địa hóa, hãy tặng một **Star** hoặc mời tác giả một ly cà phê theo các cách bên dưới. Mỗi đóng góp sẽ giúp phát triển tính năng và sửa lỗi cho các phiên bản sau.

<div align="center">

<a href="https://whale-star.whale-star.workers.dev/">
  <img src="https://whale-star.whale-star.workers.dev/?repo=yschdxm/renpy-translator" alt="Tặng một Star nhé~" width="660">
</a>

<sub>🐳 Ảnh cổ vũ từ <a href="https://github.com/yschdxm/whale-star"><strong>whale-star</strong></a>, dịch vụ ảnh cổ vũ README của Whale Star tự nâng cấp ảnh theo số GitHub Star. Bạn cũng có thể gắn một ảnh vào kho mã của mình.</sub>

<br><br>

<a href="https://ifdian.net/a/yschdxm"><img width="660" src="https://raw.githubusercontent.com/yschdxm/renpy-translator/sponsors/sponsors.svg" alt="♥ Afdian"></a>
<br>
<a href="https://www.patreon.com/c/yschdxm"><img width="660" src="https://raw.githubusercontent.com/yschdxm/renpy-translator/sponsors/patreon.svg" alt="Patreon"></a>

<br>

<a href="https://ifdian.net/a/yschdxm"><img width="200" src="https://pic1.afdiancdn.com/static/img/welcome/button-sponsorme.png" alt="Ủng hộ tôi trên Afdian"></a>
<a href="https://www.patreon.com/c/yschdxm"><img width="200" src="https://img.shields.io/badge/Patreon-FF424D?style=for-the-badge&logo=patreon&logoColor=white" alt="Patreon"></a>

<br>

| Alipay | WeChat Pay |
| :---: | :---: |
| <img src="../../.github/assets/alipay.png" alt="Mã nhận tiền Alipay" height="320"> | <img src="../../.github/assets/wechat-pay.png" alt="Mã nhận tiền WeChat Pay" height="320"> |

</div>
