# Công cụ dịch game Ren'Py · Hướng dẫn sử dụng

[README](README.md) · [Tải xuống](https://github.com/yschdxm/renpy-translator/releases) · [简体中文 / Languages](../使用说明.md)

**Nhập**　PC ZIP · macOS .app ZIP · Android APK (+ OBB / Split APK / RPA) · XAPK · APKS · ZIP (ZIP / APK + RPA)

ZIP có thể chứa thư mục, tệp ZIP trò chơi lồng bên trong hoặc APK kèm các tệp RPA. Bạn cũng có thể chọn các tệp RPA riêng cùng gói chính. Nếu phát hiện nhiều trò chơi hoặc nền tảng, hãy giải nén ZIP ngoài cùng và chọn một phiên bản.

Gói gốc cùng phiên bản cho nền tảng đích (không bắt buộc) · ZIP / APK / XAPK / APKS

**Xuất**　PC ZIP (Windows + Linux) · macOS .app ZIP · Android APK (Thử nghiệm)

Dùng công cụ dịch Ren'Py để nhập thư mục trò chơi hoặc tệp ZIP vào dự án cục bộ, soát lại bản dịch rồi xuất một bản sao của trò chơi để kiểm thử.

Chỉ nhập trò chơi từ nguồn đáng tin cậy mà bạn được phép xử lý. Yêu cầu gửi đến mô hình có thể chứa văn bản gốc, bản dịch và ngữ cảnh, đồng thời có thể phát sinh chi phí. Hãy dịch thử một đoạn ngắn trước.

**Lần đầu sử dụng.** Chọn ngôn ngữ ứng dụng trong **Tùy chọn**, rồi kiểm tra kết nối trong **Cấu hình mô hình**. Bấm dấu **?** cạnh tiêu đề trang để mở chương tương ứng. Ảnh minh họa vị trí thao tác, còn tên nút tùy ngôn ngữ giao diện đang dùng.

Cấu hình mô hình → Tạo dự án → Tên và nhân vật → Chuỗi giao diện → Hội thoại → Cấu hình phông chữ → Xuất trò chơi

**Ngôn ngữ khác · Languages**

[English](../en/guide.md) · [繁體中文](../zh-Hant/guide.md) · [日本語](../ja/guide.md) · [한국어](../ko/guide.md) · [Español](../es/guide.md) · [Français](../fr/guide.md) · [Deutsch](../de/guide.md) · [Italiano](../it/guide.md) · [Português](../pt/guide.md) · [Nederlands](../nl/guide.md)

[Svenska](../sv/guide.md) · [Dansk](../da/guide.md) · [Norsk](../no/guide.md) · [Suomi](../fi/guide.md) · [Polski](../pl/guide.md) · [Čeština](../cs/guide.md) · [Română](../ro/guide.md) · [Magyar](../hu/guide.md) · [Türkçe](../tr/guide.md) · [Ελληνικά](../el/guide.md)

[Русский](../ru/guide.md) · [Українська](../uk/guide.md) · [Български](../bg/guide.md) · [Српски](../sr/guide.md) · [العربية](../ar/guide.md) · [فارسی](../fa/guide.md) · [עברית](../he/guide.md) · [اردو](../ur/guide.md) · [हिन्दी](../hi/guide.md) · [বাংলা](../bn/guide.md)

[मराठी](../mr/guide.md) · [தமிழ்](../ta/guide.md) · [తెలుగు](../te/guide.md) · [Tiếng Việt](guide.md) · [Bahasa Indonesia](../id/guide.md) · [Bahasa Melayu](../ms/guide.md) · [Filipino](../fil/guide.md) · [ไทย](../th/guide.md) · [ខ្មែរ](../km/guide.md) · [မြန်မာ](../my/guide.md)

## 1. Cấu hình mô hình

Trang chủ → Cài đặt → Cấu hình mô hình

![Cấu hình mô hình](../screenshots/07-settings.png)

Chọn nhà cung cấp hoặc thiết lập API tương thích của riêng bạn, nhập khóa và ID mô hình, rồi kiểm tra kích thước cửa sổ ngữ cảnh và độ dài đầu ra tối đa. Kiểm tra kết nối, lưu và kích hoạt cấu hình.

Bấm **Lấy danh sách mô hình** để đọc trực tuyến danh mục mô hình của tài khoản hiện có rồi bổ sung vào danh sách chọn. Thao tác chỉ đọc danh mục mô hình và không gửi văn bản cần dịch. Các nền tảng có nhiều mô hình như SiliconFlow, OpenRouter có thể lấy danh sách trực tuyến rồi chọn. Khi chọn **API tương thích OpenAI tùy chỉnh**, bạn có thể tự điền Base URL và ID mô hình để giữ cách tương thích của cổng đặc biệt.

- **Cửa sổ ngữ cảnh** là tổng dung lượng thực tế mà dịch vụ cung cấp (`1 K = 1,024 Tokens`, `1 M = 1,048,576 Tokens`). Với mô hình cục bộ, nhập dung lượng đang dùng.
- **Độ dài đầu ra tối đa** là số token đầu ra cho phép trong mỗi yêu cầu, dùng để giới hạn việc sinh văn bản và tự điều chỉnh lô.
- Token suy luận được tính vào độ dài đầu ra tối đa. Mọi chức năng dịch và rà soát đều dùng giới hạn này.

Trong cài đặt nâng cao, có thể điều chỉnh nhiệt độ và chế độ suy luận. Bộ nhớ đệm tường minh mặc định tắt, chỉ khả dụng với một số tổ hợp địa chỉ và mô hình. Việc ghi hoặc lưu dữ liệu trong bộ nhớ đệm có thể mất phí.

Khi đổi dịch vụ hoặc mô hình, hãy kiểm tra lại dung lượng và đơn giá. Khi nâng cấp, cửa sổ ngữ cảnh của cấu hình cũ được đổi từ K sang token. Giá trị 1000 từng biểu thị chưa chỉ định giới hạn đầu ra nên sẽ được để trống khi nâng cấp. Hãy điền lại theo giới hạn thực tế. Trong cấu hình mới, có thể chọn 1000 làm giới hạn cụ thể.

`1 K = 1,024 Tokens` · `1 M = 1,048,576 Tokens`

Cấu hình đang hoạt động áp dụng cho mọi dự án. Xem SDK và thư mục dữ liệu ở chương 2, MCP ở chương 16 và thống kê mức sử dụng ở chương 19.

## 2. Cấu hình đường dẫn

![Cấu hình đường dẫn](../screenshots/11-paths.png)

### Ren'Py SDK

Khi tạo, cập nhật hoặc xuất dự án, chương trình ưu tiên SDK đúng phiên bản engine và tự tải nếu thiếu. Nếu không lấy được đúng phiên bản, chương trình dùng bản mới nhất trong cùng dòng phiên bản chính và ghi rõ vào nhật ký tác vụ. SDK nằm trong thư mục `tools/` của thư mục dữ liệu.

### Thư mục dữ liệu

Nơi lưu dự án, cấu hình, nhật ký và tệp xuất. Trước khi di chuyển, hãy đợi các tác vụ kết thúc, lưu một bản sao đầy đủ và chọn thư mục trống. Giữ dịch vụ hoạt động trong lúc di chuyển. Nếu đổi vị trí sao lưu trò chơi gốc sang một thư mục ngoài, các bản sao lưu hiện có vẫn ở vị trí cũ.

`tools/` · `projects/` · `config/` · `data/` · `fonts/` · `backups/` · `exports/`

Trước khi nâng cấp phần mềm, hãy xuất gói dự án, dừng dịch vụ chạy nền rồi sao chép toàn bộ thư mục dữ liệu. Cất riêng bản sao lưu của trò chơi gốc. Khi quay về phiên bản trước, hãy mở bản sao trước khi nâng cấp bằng phiên bản cũ và lưu riêng các bản dịch tạo bằng phiên bản mới.

> Lưu bản sao lưu đầy đủ bên ngoài cả hai thư mục và chừa đủ chỗ để sao chép toàn bộ dữ liệu. Ứng dụng sao chép và kiểm tra tệp trước khi chuyển, sau đó chỉ xóa bản gốc trùng khớp. Việc cập nhật ứng dụng không yêu cầu di chuyển dữ liệu.

## 3. Quản lý dự án

![Quản lý dự án](../screenshots/01-projects.png)

Trước khi sửa hoặc cập nhật dự án, hãy lưu thay đổi và đóng các thẻ của dự án trong mọi cửa sổ.

Trên Trang chủ, bạn có thể quản lý dự án, cấu hình mô hình, xem thống kê mức sử dụng và nhật ký ứng dụng. Từ thư viện dự án trên Trang chủ, bạn có thể mở nhiều dự án cùng lúc và làm việc với từng dự án trên một thẻ riêng.

Nhấn `Ctrl+Shift+M` để mở thẻ đang dùng trong một cửa sổ riêng hoặc `Ctrl+Shift+Alt+M` để đưa thẻ về cửa sổ chính. Nếu không mở được cửa sổ mới, thẻ ban đầu vẫn mở. Khi bạn kéo thẻ, thẻ di chuyển theo con trỏ chuột.

Theo mặc định, các dự án dùng mô hình chung. Bạn có thể chọn cấu hình khác trong mục “Chế độ dịch” của dự án. Nếu xóa cấu hình đó, hãy chọn lại trước khi gửi yêu cầu mới.

Kéo thẻ dự án vào thanh thẻ của cửa sổ khác để chuyển thẻ sang đó. Cửa sổ phụ tự động đóng khi bạn chuyển hoặc đóng thẻ cuối cùng. Bạn cũng có thể kéo thẻ ra ngoài để mở cửa sổ mới. Bản nháp cục bộ được lưu tự động. Chọn Lưu để áp dụng thay đổi vào dự án. Trong thư viện dự án, chọn Bản nháp · Xuất để lấy cả những bản nháp đã giữ lại khi xóa dự án. Qua mạng LAN, bản nháp chỉ tồn tại trong phiên trình duyệt hiện tại.

Gói dự án lưu lại công việc dịch thuật, bản sao lưu của trò chơi gốc dùng để sửa lỗi hoặc tạo dự án khác, còn trò chơi đã xuất dùng để chạy thử. Ba loại này không thể thay thế cho nhau.

### Tạo dự án

![Quản lý dự án](../screenshots/08-new-project.png)

Khi tạo dự án, hãy chọn một trong 41 ngôn ngữ đích. Mặc định, ngôn ngữ đích theo ngôn ngữ giao diện, nhưng bạn có thể chỉ định trong phần tùy chọn. Để dịch sang ngôn ngữ khác, hãy tạo dự án riêng từ trò chơi gốc.

Chọn thư mục trò chơi gốc có thư mục con `game/`, tải ZIP lên hoặc dùng bản sao lưu trò chơi gốc. Dùng thư viện dự án để nhập gói dự án có sẵn. Khi tạo dự án, chương trình giải nén `.rpa` nếu cần, gọi unrpyc cho tệp `.rpyc` thiếu mã nguồn, rồi dùng Ren'Py SDK để tạo mẫu dịch và nhập vào SQLite. Gói Windows có kèm thành phần dịch ngược.

Nếu phát hiện bản dịch có sẵn khi tạo hoặc cập nhật dự án ở chế độ nền, hộp thoại xác nhận sẽ mở lại.

Khi tạo hoặc cập nhật dự án, ứng dụng nhận diện các tên gọi thay thế phổ biến của cả 41 ngôn ngữ đích. Ví dụ, `chinese` và `schinese` đều chỉ tiếng Trung giản thể. Nếu “Đã tìm thấy bản dịch có sẵn” chỉ có một bản dịch được xác định rõ là đúng ngôn ngữ đích, hãy chọn **Nhập bản dịch có sẵn**, **Xóa bản dịch và dịch lại** hoặc **Hủy**.

Nếu có nhiều bản dịch, hãy xem trước, đánh dấu các bản cần nhập rồi nhấn **Nhập các bản dịch đã chọn**. Với biến thể vùng miền hoặc mã chưa nhận diện, chỉ đánh dấu sau khi xác nhận bản dịch phù hợp với ngôn ngữ đích hiện tại. Nếu không có bản khớp rõ ràng, có thể chọn **Bỏ qua bước nhập**. Nếu thiếu chú thích chứa nguyên văn, ứng dụng sẽ khôi phục bản dịch của các câu thoại khớp với mẫu của trò chơi.

Chỉ có thể xóa khi xác định được thư mục thuộc về bản dịch đích. Ứng dụng chỉ xóa bản dịch này khỏi bản sao trò chơi rồi tạo lại mẫu. Trò chơi gốc, các bản dịch ngôn ngữ khác và bản dịch thủ công trong dự án vẫn nguyên vẹn. Không có yêu cầu tính phí nào được gửi tự động.

Sửa ngôn ngữ nhận diện của văn bản gốc chỉ thay đổi thông tin nguồn. Ngôn ngữ đích của dự án được giữ khi cập nhật, sửa hoặc nhập gói. Nhập từ dự án khác yêu cầu hai dự án có cùng ngôn ngữ đích, kể cả phân biệt tiếng Trung giản thể và phồn thể. Với dự án cũ có lớp dịch chưa nhận diện được, hãy sao lưu rồi kiểm tra ngôn ngữ bản dịch trong **Ngôn ngữ dự án**. Xác nhận cấu hình sẽ không chuyển ngữ bản dịch.

`.rpa` → `.rpyc` / `.rpy` → Ren'Py SDK → `game/tl/` → SQLite

### Sao lưu trò chơi

**Sao lưu trò chơi** giữ các tệp gốc trước khi xử lý. **Xuất gói dự án** giữ công việc dịch thuật. Gói dự án không kèm bản sao lưu trò chơi gốc. Có thể bật hoặc tắt sao lưu riêng khi tạo dự án hay cập nhật. Bản sao dùng ZIP không nén, xấp xỉ dung lượng trò chơi. ZIP tải lên còn cần chỗ giải nén tạm.

Mặc định lưu trong `backups/originals/`. Có thể đổi sang thư mục ngoài mà vẫn giữ các bản hiện có ở vị trí cũ. Gói có nội dung giống nhau chỉ lưu một bản. Nếu việc tạo hoặc cập nhật dự án chưa xong, có thể tìm bản sao lưu đã hoàn tất trong **Chưa liên kết**.

- Với dự án cũ, chọn bổ sung bản sao lưu rồi cung cấp thư mục hoặc ZIP của trò chơi gốc cùng phiên bản.
- **Sửa dự án** ưu tiên bản sao lưu đã liên kết và kiểm tra SHA-256 trước khi dùng. Cũng có thể tạo dự án mới từ bản sao đó. Khi kiểm tra và giải nén bản sao lưu, bạn sẽ thấy dung lượng đã xử lý và tổng dung lượng.
- Xóa dự án vẫn giữ bản sao lưu trò chơi gốc. Mặc định giữ hai phiên bản cũ gần nhất. Các bản cũ hơn được đánh dấu có thể dọn dẹp. Hãy kiểm tra dự án liên kết, đánh dấu bản cần xóa rồi xác nhận. Xóa bản sao trò chơi gốc vẫn giữ bản dịch.
- Nếu kiểm tra bản sao lưu thất bại, hãy cung cấp lại trò chơi gốc. Nếu nguồn chứa liên kết tượng trưng hoặc junction, hãy tự giữ bản gốc và tắt sao lưu cho thao tác này.

### Quản lý dự án

Các tác vụ nền vẫn tiếp tục khi bạn quay lại Trang chủ hoặc đóng thẻ dự án. Trước khi cập nhật, đổi tên hoặc xóa dự án, hãy lưu các thay đổi và đóng thẻ của dự án đó.

| Nút | Tác dụng |
|---|---|
| Mở | Mở dự án trên một thẻ riêng hoặc chuyển đến thẻ đó nếu đã mở |
| Đổi tên | Đổi tên dự án và giữ ngôn ngữ đích |
| Cập nhật phiên bản | Nâng cấp dự án khi có bản trò chơi mới, xem chương 12 |
| Sửa dự án | Làm mới dự án cũ bằng trò chơi gốc và kế thừa bản dịch |
| Xuất | Tạo gói để sao lưu hoặc nhập trên máy khác |
| Xóa | Xóa dữ liệu dự án và giữ trò chơi gốc |

## 4. Tên và nhân vật

![Tên và nhân vật](../screenshots/02-names.png)

Khi dịch tên và phân tích nhân vật, ứng dụng dùng thuật ngữ dự án lấy từ cả hội thoại và chuỗi giao diện. Chỉ bỏ qua bản dịch giao diện tham khảo tích hợp sẵn.

Bạn có thể bổ sung tên và phân tích nhân vật dần trong khi dịch. Hãy ưu tiên tên dịch của các nhân vật chính để giữ cách gọi nhất quán.

- **Xử lý nhân vật theo nhóm.** Chọn các nhân vật, bấm **Dịch các mục đã chọn** rồi chọn dịch và phân tích, chỉ dịch tên hoặc chỉ phân tích. Ô chọn ở đầu bảng chỉ áp dụng cho trang hiện tại. Dùng menu bên cạnh để chọn tất cả kết quả lọc. Nhân vật không có tên hiển thị không thể được chọn. Lựa chọn được giữ khi chuyển trang và bị xóa khi đổi tìm kiếm hoặc bộ lọc. Dùng **Bỏ chọn** hoặc Esc để trở về menu đầy đủ. Thao tác hàng loạt chỉ điền các mục còn thiếu và giữ tên dịch, tùy chọn giữ tên gốc và hồ sơ hiện có.
- **Xóa bản dịch.** Xóa tất cả tên dịch của các nhân vật đã chọn, gồm tên do AI dịch và tên nhập thủ công. Tùy chọn giữ tên gốc, hồ sơ phân tích và bản dịch hội thoại hiện có vẫn được giữ.
- **Xóa kết quả phân tích.** Chỉ xóa hồ sơ phân tích của các nhân vật đã chọn. Tên dịch và bản dịch hội thoại hiện có vẫn được giữ.

Hãy chọn tất cả thành viên trong nhóm trùng tên trước khi xóa bản dịch.

**Có thể có chú thích**　Lọc tên đã lưu để kiểm tra phần giải thích biến. Tên mới bị đánh dấu sẽ không được lưu hay tự động dịch lại.

**Kiểm tra bản dịch**　Trên các trang “Tên và nhân vật”, “Chuỗi giao diện” và “Hội thoại”, hệ thống chỉ kiểm tra các mục đã dịch. “Tổng quan” hiển thị số mục cần xem lại. Hãy sửa và lưu bản dịch. Bạn có thể bỏ qua cảnh báo và gợi ý nhưng không thể bỏ qua lỗi. Khi bản gốc hoặc bản dịch thay đổi, hệ thống sẽ kiểm tra lại. Chọn các mục và xác nhận “Dịch lại bằng AI”. Thao tác này chỉ tạo bản nháp và có thể mất phí. Hệ thống vẫn kiểm tra lại độ an toàn trước khi xuất.

### Giữ tên gốc

Bật **Giữ tên gốc** để dùng tên gốc trong hội thoại và chuỗi đã liên kết, đồng thời giữ tên dịch đã nhập. Với dự án cũ, hãy xác nhận liên kết trong **Rà soát liên kết tên**. Hội thoại và chuỗi mới dịch sẽ liên kết những tên nhận diện được rõ ràng. Khi đổi tên dịch hoặc bật tắt tùy chọn giữ tên gốc, văn bản đã liên kết sẽ cập nhật. Có thể sửa một chỗ thành biệt danh để giữ cách gọi riêng ở chỗ đó. Hãy xuất lại trò chơi để thấy thay đổi.

Để chuyển thiết lập cũ, lọc các nhân vật có tên dịch trùng tên gốc rồi chọn **Chuyển đổi thiết lập giữ tên gốc cũ**. Bỏ chọn các tên trùng đã nhập thủ công mà bạn muốn giữ. Khi xác nhận, ứng dụng sẽ xóa các tên dịch trùng đã chọn, bật **Giữ tên gốc** và liên kết bản dịch hiện có trong toàn dự án.

### Rà soát liên kết tên

Theo mặc định, ứng dụng loại các từ thông dụng viết thường như `you` và `woman` trước khi kiểm tra nhân vật trùng tên. Với hệ chữ không phân biệt chữ hoa và chữ thường, ứng dụng kiểm tra cách xưng hô và ranh giới từ của ngôn ngữ đó.

Theo mặc định, cách gọi chung chỉ xuất hiện trong bản dịch sẽ không khiến dòng đó cần được xét duyệt. Ứng dụng cũng xem phần văn bản tiếp theo để nhận biết đại từ ở đầu câu. Nếu cách gọi là tên nhân vật, hãy đánh dấu là tên riêng.

Một số mô tả, nghề nghiệp và nhãn phương tiện chỉ có trong bản dịch được nhóm theo nhân vật. Xem ví dụ và xác nhận chế độ tự động để duyệt từng dòng. Có thể lọc dòng chờ duyệt theo nhân vật. Khi tên cũng là từ thông dụng hoặc chỉ khác cách viết hoa mạo từ, một bản dịch khớp duy nhất có thể gợi ý liên kết. Kiểm tra trước khi xác nhận. Các tên đã biết chỉ xuất hiện trong bản dịch được tô màu cam để bạn kiểm tra.

Khi tìm các từ có thể là tên mới, ứng dụng lọc bỏ những hư từ thường gặp, lời hét viết toàn chữ hoa và nhãn chung. Với tiếng Đức và các hệ chữ không phân biệt chữ hoa và chữ thường, ứng dụng không dựa vào chữ hoa để đoán tên. Khi rà soát nhân vật và cách xưng hô, ứng dụng dựa vào ngôn ngữ nguồn để phân biệt tên nghề nghiệp với các cách gọi khác và nhãn chung. Đại từ và từ chỉ nhóm người không được coi là tên nghề nghiệp.

Từ trang tổng quan có thể mở thẳng các mục cần quyết định. Nếu nhiều nhân vật lấy tên từ cùng một biến, bạn có thể chọn tên dịch dùng trong nội dung. Mỗi nhân vật vẫn được quản lý riêng.

1. Trong **Có thể liên kết trực tiếp**, chọn một câu bên trái. Bên phải hiển thị văn bản gốc, bản dịch hiện tại và kết quả liên kết. Xác nhận xong sẽ chuyển đến câu tiếp theo.
2. Trong **Cần xem xét**, kiểm tra lý do và ngữ cảnh. Nếu tên chỉ một nhân vật, chọn liên kết thủ công, chọn nhân vật rồi điền tên thật sự xuất hiện trong câu. Chỉ chọn số thứ tự khi đoạn đó lặp lại. Lưu sẽ thay toàn bộ liên kết của câu. Bỏ qua câu nếu đó là từ thông dụng hoặc biệt danh cần giữ riêng.
3. Mục đề nghị bỏ qua gồm các từ thông dụng, đại từ hoặc tên bị lược bỏ mà AI nhận diện với độ tin cậy cao. Có thể chọn nhiều mục và bỏ qua. Hãy kiểm tra các mục xung đột để xác định bản dịch sai hoặc liên kết không hợp lệ.
4. Trong các manh mối khác có văn bản không khớp nhân vật đã biết. Mục đã xử lý cho phép kiểm tra các câu đã liên kết hoặc đã bỏ qua. Hủy liên kết và bỏ qua sẽ khôi phục bản dịch đã lưu.

Trong mục đã xử lý, có thể chọn trên nhiều trang và hoàn tác các mục đã chọn để gỡ liên kết và khôi phục bản dịch đã lưu. Tên dịch trong bảng nhân vật được giữ. Nếu hoàn tác việc bỏ qua, liên kết cũ được khôi phục khi còn hợp lệ và văn bản chưa đổi. Nếu phiên bản cũ không lưu liên kết, nhân vật không còn hợp lệ hoặc văn bản đã đổi, ứng dụng giữ nội dung hiện tại rồi đối chiếu lại.

Các mục đã đánh dấu được giữ khi chuyển trang. Ô chọn ở đầu bảng chỉ áp dụng cho trang hiện tại. “Chọn tất cả kết quả lọc” áp dụng cho mọi trang. Trước khi gửi AI rà soát, hãy kiểm tra số lượng mục, cách xử lý kết quả cũ và ngân sách token trong cài đặt nâng cao.

- **Chỉ tạo đề xuất:** xem xét trước khi áp dụng.
- **Cân bằng (khuyến nghị):** tự áp dụng kết quả có độ tin cậy cao, giữ phần còn lại ở dạng đề xuất hoặc chờ xác nhận.
- **Tự động áp dụng:** áp dụng tối đa trong giới hạn an toàn. Vẫn có thể hoàn tác theo lô.

Hoàn tác một lô sẽ giữ các chỉnh sửa sau đó. Nếu tác vụ lỗi hoặc gián đoạn, hãy kiểm tra tác vụ gốc trong **Trung tâm tác vụ**. Thử lại chỉ xử lý phần chưa xong trong phạm vi ban đầu. Nếu không xác định được phạm vi, hãy quay lại trang gốc để chọn lại. Yêu cầu đã gửi vẫn có thể bị tính phí.

## 5. Chuỗi giao diện

![Chuỗi giao diện](../screenshots/03-strings.png)

Trong **Bắt đầu dịch**, chọn dịch tất cả mục chưa dịch, dịch kết quả lọc hiện tại hoặc dịch trang hiện tại. Có thể tìm theo văn bản gốc hoặc bản dịch.

- Bấm bản dịch để mở trình sửa nhiều dòng và đối chiếu văn bản gốc. Nhấn Enter để xuống dòng, rồi bấm **Lưu** hoặc nhấn Ctrl/⌘+Enter. Khi lưu thất bại, bản nháp được giữ. Nếu chọn hủy, thay đổi đang sửa sẽ bị bỏ.
- Lựa chọn ở đầu dòng được giữ khi chuyển trang. Ô chọn ở đầu bảng chỉ áp dụng cho trang hiện tại. **Chọn tất cả kết quả lọc** áp dụng cho mọi trang. **Dịch các mục đã chọn** chỉ dịch các mục chưa dịch trong vùng chọn. Để dịch lại, hãy kiểm tra phạm vi, bấm **Xóa bản dịch của các mục đã chọn** rồi xác nhận. Các mục sẽ trở về trạng thái **Chưa dịch**.
- **Tìm và thay thế bản dịch** tìm chuỗi nguyên văn, phân biệt hoa thường, trên tất cả các trang trong phạm vi lọc. Kiểm tra số mục, số lần khớp và đối chiếu tối đa 30 mục đầu trước khi áp dụng. Thao tác chỉ sửa bản dịch và có thể khớp cả biến hoặc thẻ. Nếu bản dịch liên quan thay đổi sau khi xem trước, hãy xem trước lại.
- Dùng **Dịch bằng AI** trên từng dòng để dịch lại dòng đó. Mở **Ngữ cảnh** để xem vị trí trong mã nguồn.

### Văn bản nhúng

Tác vụ tạo dự án hiển thị tiến độ quét văn bản nhúng và liên kết tên. Tác vụ kết thúc khi cả hai bước đã hoàn tất trên máy mà không gọi mô hình. Sau khi cập nhật dự án, ứng dụng chạy ngầm để quét văn bản nhúng mà không gọi mô hình. Theo dõi trong **Tổng quan dự án** hoặc mở phần rà soát từ trang chuỗi. Với dự án cũ hoặc đã sửa mã nguồn thủ công, có thể quét lại.

Sau khi quét lại dự án cũ, bạn có thể kiểm tra văn bản cố định được truyền qua nhiều tập lệnh đến giao diện, như nội dung tin nhắn, các lựa chọn trả lời và tiêu đề danh sách. Chỉ áp dụng kết quả trích xuất khi đã xác nhận văn bản dùng để hiển thị. Các đối số cố định này chỉ được ghi vào bảng dịch. Hãy giữ nguyên đích nhảy, tên tài nguyên và các giá trị dùng trong logic trò chơi. Quá trình quét bỏ qua chữ trong ảnh.

1. Chọn văn bản bên trái để xem căn cứ, ngữ cảnh mã nguồn và cách áp dụng bên phải. Có thể lọc theo nội dung, tệp và loại.
2. Có thể thêm các mục đề xuất trích xuất qua nhiều trang. Với mục cần xem xét, xử lý thủ công hoặc dùng AI để rà soát sơ bộ. Mục chỉ dùng làm tài nguyên hoặc logic thuộc nhóm đề xuất bỏ qua. Mục có rủi ro có thể vừa dùng để hiển thị vừa phục vụ logic, vì vậy hãy kiểm tra mã nguồn. Có thể chọn nhiều mục để bỏ qua hoặc đưa vào danh sách chờ. Ứng dụng sẽ cảnh báo khi thêm mục có rủi ro.
3. Thao tác thêm vào danh sách chờ và bỏ qua được lưu tự động. Kiểm tra hoặc loại mục khỏi danh sách chờ trước khi chọn áp dụng trích xuất. Ứng dụng sẽ xử lý toàn bộ mục đang chờ, bất kể bộ lọc. Khi thành công, mục mới xuất hiện trên trang chuỗi.
4. Trong các mục đã xử lý, lọc theo đã trích xuất hoặc đã bỏ qua. Có thể hoàn tác lựa chọn hỗn hợp qua nhiều trang. Hoàn tác trích xuất sẽ tạo lại bảng dịch, giữ các chuỗi và bản dịch hiện có. Văn bản giống nhau ở vị trí khác vẫn có thể dùng bản dịch.

Khớp theo bảng dịch giữ nguyên tập lệnh. Ký hiệu dịch trong mã nguồn và mẫu văn bản động chỉ được sửa trong bản sao xuất ra. Rà soát bằng AI sẽ gửi các mục ứng viên và mã liên quan. Hãy xác nhận phạm vi trước khi gửi.

Sau khi xảy ra lỗi hoặc gián đoạn, trước tiên hãy kiểm tra tác vụ ban đầu trong trung tâm tác vụ. Nếu có thể thử lại, chỉ xử lý những mục chưa hoàn tất trong phạm vi ban đầu. Nếu không xác nhận được phạm vi, hãy quay lại trang ban đầu và chọn lại. Các yêu cầu đã gửi vẫn có thể bị tính phí.

## 6. Hội thoại

![Hội thoại](../screenshots/04-dialogue.png)

Trong **Bắt đầu dịch**, chọn trang hiện tại, kết quả lọc, tất cả mục chưa dịch hoặc một nhân vật. **Dịch các mục đã chọn** chỉ bổ sung bản dịch còn thiếu trong vùng chọn. Bấm bản dịch để sửa thủ công rồi nhấn Ctrl/⌘+Enter để lưu.

Bạn có thể bổ sung tên và phân tích nhân vật dần trong khi dịch. Hãy ưu tiên tên dịch của các nhân vật chính để giữ cách gọi nhất quán.

### Chế độ dịch

- **Chuyên sâu:** ưu tiên chất lượng với đặc điểm nhân vật, trích xuất thuật ngữ, hướng dẫn văn phong và ngữ cảnh.
- **Nhẹ:** dùng bảng thuật ngữ, tên nhân vật và gợi ý dịch.
- **Chỉ dịch theo lô:** xử lý lô hiện tại mà không đính kèm tài liệu tham khảo bổ sung.

### Hướng dẫn văn phong

Mở hướng dẫn trong menu thao tác khác. Có thể tự viết hoặc để AI tạo từ lời thoại mẫu. Sau khi lưu, bật hướng dẫn văn phong trong phần tinh chỉnh để gửi kèm yêu cầu.

### Tinh chỉnh

- **Số câu tham khảo** đặt từ 0 đến 200. Giá trị 0 sẽ không đính kèm câu tham khảo. Khi dịch một câu, chương trình lấy tối đa số câu đã đặt cho mỗi phía. Khi dịch theo lô, chương trình chỉ lấy các câu trước mục đầu tiên. Khi thiếu chỗ trong cửa sổ ngữ cảnh, chương trình tự giảm số câu tham khảo.
- **Số câu mỗi lô** tự điều chỉnh theo cửa sổ ngữ cảnh, giới hạn đầu ra và độ dài văn bản thực tế.

- **Ngữ cảnh**: xem nhãn tập lệnh và các câu quanh câu đang dịch,để nhận diện giọng.

Chọn **Dừng sau khi hoàn tất lô hiện tại** sẽ chờ các yêu cầu đã gửi trả về và lưu kết quả, rồi không phát lô mới hay thử lại nữa. Dừng ngay sẽ ngắt yêu cầu hiện tại, nhà cung cấp vẫn có thể tính phí.

Sau khi xảy ra lỗi hoặc gián đoạn, trước tiên hãy kiểm tra tác vụ ban đầu trong trung tâm tác vụ. Nếu có thể thử lại, chỉ xử lý những mục chưa hoàn tất trong phạm vi ban đầu. Nếu không xác định được phạm vi, hãy quay lại trang gốc để chọn lại. Yêu cầu đã gửi vẫn có thể bị tính phí.

Khi dịch hàng loạt hội thoại hoặc văn bản giao diện, ứng dụng tự động thử lại nếu luồng phản hồi bị ngắt. Mỗi yêu cầu được thử tối đa 3 lần kể cả lần đầu và có thể bị tính phí nhiều lần. Tác vụ dừng nếu hết thời gian chờ phần đầu hoặc phần tiếp theo của phản hồi.

## 7. Bảng thuật ngữ

![Bảng thuật ngữ](../screenshots/05-glossary.png)

- **Thêm**　Văn bản gốc (bắt buộc) · Bản dịch · Nguồn trích xuất (Hội thoại / Chuỗi giao diện / Chưa chỉ định)
- **Cách thêm**　AI / Thủ công / Nhập / Rà soát tên nhân vật
- **Tìm kiếm**: tìm gần đúng theo văn bản gốc hoặc bản dịch. Có thể sắp xếp theo cột văn bản gốc, bản dịch, cách thêm và thời điểm tạo.
- **Sửa bản dịch**: bấm vào bản dịch để sửa trực tiếp. Thay đổi sẽ được dùng ngay cho lần dịch tiếp theo.
- **Xóa**: yêu cầu xác nhận lần nữa.

Lựa chọn được giữ khi chuyển trang. Ô chọn ở đầu bảng chỉ áp dụng cho trang hiện tại. **Chọn tất cả kết quả lọc** áp dụng cho mọi trang.

- **Xóa bản dịch của các mục đã chọn**　Chỉ xóa các bản dịch đã chọn. Giữ nguyên văn bản gốc, nguồn trích xuất và cách thêm.
- **Xóa các mục đã chọn** yêu cầu xác nhận và xóa vĩnh viễn cả mục lẫn bản dịch. Thao tác này không thể hoàn tác.

Sau khi bật bảng thuật ngữ, bạn có thể tham khảo các thuật ngữ liên quan khi dịch tiếp. Việc sửa thuật ngữ không ghi đè các bản dịch hiện có.

## 8. Xuất và nhập bản dịch

Các trang **Hội thoại**, **Chuỗi giao diện**, **Tên và nhân vật** và **Bảng thuật ngữ** đều có nút **Xuất** và **Nhập**. Ba trang đầu còn có **Nhập từ dự án khác**.

**Xuất.** Chọn loại nội dung, định dạng và các cột cần xuất. Có thể kết hợp bốn loại nội dung, trong đó loại của trang hiện tại được chọn sẵn. Từ hộp thoại, bạn có thể tải tệp xuống hoặc mở thư mục chứa tệp.

- **Excel (.xlsx):** mỗi loại nằm trên một trang tính, tiêu đề in đậm và hàng đầu được cố định.
- **Word (.docx):** mỗi loại nằm trong một bảng riêng.
- **Word để dịch (.docx):** mỗi dòng chỉ có một mục văn bản gốc để gửi người dịch rồi nhập lại.
- **Văn bản (.txt):** văn bản thuần chia theo phần, mở được bằng Notepad.
- **JSON (.json):** dữ liệu có cấu trúc để xử lý bằng chương trình hoặc nhập lại.

Trang hội thoại và chuỗi có thể xuất riêng kết quả lọc theo từ khóa, nhân vật và các điều kiện hiện tại.

**Nhập.** Khi chọn tệp, ứng dụng ghi dữ liệu và báo số mục đã cập nhật, kèm số mục không khớp.

- **JSON do công cụ này xuất:** đối chiếu theo văn bản gốc, bất kể thứ tự. Mọi mục có cùng văn bản gốc đều được cập nhật. Thuật ngữ chưa có sẽ được thêm.
- **Word để dịch:** thay từng dòng văn bản gốc bằng bản dịch rồi nhập lại. Ứng dụng đối chiếu theo vị trí dòng. **Khi nhập, hãy chọn lại đúng loại và phạm vi nội dung đã chọn lúc xuất.** Số dòng sai sẽ gây lỗi. Chọn sai loại hoặc phạm vi có thể gán bản dịch nhầm mục ngay cả khi số dòng bằng nhau. Dòng giữ nguyên văn bản gốc được bỏ qua vì được xem là chưa dịch.

**Nhập từ dự án khác.** Chỉ dùng giữa các dự án có cùng ngôn ngữ đích. Chọn dự án nguồn và loại nội dung, xem trước rồi xác nhận.

- Mục chưa dịch ở dự án hiện tại được chọn sẵn.
- Khi hai bản dịch khác nhau, hãy đối chiếu văn bản gốc, bản dịch hiện tại và bản dịch nguồn rồi chọn dùng bản dịch nguồn hoặc giữ bản hiện tại. Có thể chọn hàng loạt.
- Mục chỉ tương tự về văn bản gốc có điểm tương đồng và cần xác nhận thủ công. Mặc định các mục này không được nhập.
- Ứng dụng bỏ qua mục có bản dịch giống nhau. Nếu dữ liệu dự án thay đổi sau khi xem trước, hãy xem trước lại rồi xác nhận.

`exports/<project>/` · `.xlsx` · `.docx` · `.txt` · `.json`

Gói dự án lưu lại công việc dịch thuật, bản sao lưu của trò chơi gốc dùng để sửa lỗi hoặc tạo dự án khác, còn trò chơi đã xuất dùng để chạy thử. Ba loại này không thể thay thế cho nhau.

## 9. Sơ đồ nhánh cốt truyện

![Sơ đồ nhánh cốt truyện](../screenshots/09-story-graph.png)

> ⚠️ **Tính năng thử nghiệm chưa được xác minh đầy đủ, không đảm bảo độ chính xác**: sơ đồ được tạo từ phân tích tĩnh tập lệnh và tóm tắt của AI. Các bước nhảy động, như túi sự kiện hoặc điều hướng bằng mã, chỉ có thể khôi phục bằng phương tiện tĩnh, vì vậy **kết quả có thể không khớp cốt truyện thực tế** (bỏ sót nhánh, ghép sai cảnh, nhận sai kết thúc). Trang này chỉ dùng để tham khảo khi dịch, không dùng làm căn cứ cốt truyện.

Mỗi thẻ cảnh có tiêu đề tóm tắt của AI, ảnh thu nhỏ, nhân vật xuất hiện và màu tiến độ dịch. Xanh lá nghĩa là đã dịch hết, vàng là dịch một phần, xám là chưa dịch. Đường nối biểu thị chuyển cảnh.

- **Tạo sơ đồ:** phân tích mã, tóm tắt từng cảnh bằng AI và ghép ảnh thu nhỏ. Lần đầu có thể mất nhiều thời gian. Tạo lại sẽ phân tích toàn bộ bằng AI. Cập nhật bổ sung chỉ xử lý nội dung mới và không chạy lại phần AI.
- Bấm `+` trên thẻ để mở nhánh tiếp theo. Tìm theo tiêu đề, tóm tắt hoặc nhãn để mở đường đi ngắn nhất. Chọn một kết thúc để chuyển đến và mở đường đi.
- **Lọc theo tệp** (chỉ lọc); bật công tắc **Bước nhảy chưa quyết định** để chọn có hiển thị các đường nối bước nhảy động mà phân tích tĩnh không xác định được hay không.
- **Đổi ảnh thu nhỏ**: mỗi cảnh có nhiều khung ứng viên, có thể chọn thủ công ngay trên thẻ.

**Kết xuất bằng engine (thử nghiệm)**: công tắc ở đầu trang dùng chung với trang sơ đồ quan hệ (bật ở một chỗ, hiệu lực ở cả hai). Tính năng này chạy mã trò chơi. Chỉ bật với trò chơi đáng tin cậy.

> ⚠️ **Kết xuất bằng engine sẽ chạy mã trò chơi**, hãy chỉ bật cho trò chơi đáng tin cậy. Trò chơi tùy biến sâu khi khởi tạo có thể kết xuất lỗi hoặc thiếu hình. Khi lỗi xảy ra, chương trình **báo lỗi rõ ràng** (không tự chuyển ngầm); tắt công tắc là quay lại ghép ảnh bằng Pillow, các chức năng khác không bị ảnh hưởng.

## 10. Sơ đồ quan hệ nhân vật

![Sơ đồ quan hệ nhân vật](../screenshots/10-relations.png)

> ⚠️ **Tính năng thử nghiệm chưa được xác minh đầy đủ, không đảm bảo độ chính xác**: quan hệ do AI suy luận từ lời thoại, **có thể không khớp quan hệ nhân vật thực tế** (bỏ sót, nhận sai, thiên lệch về lập trường). Chỉ dùng để tham khảo.

- Tạo sơ đồ bằng AI để xem các loại quan hệ theo màu. Có thể lọc theo phe và bật đường nối giữa các nhân vật cùng xuất hiện.
- Tạo lại bằng AI sẽ thay kết quả tự động trước đó và giữ các quan hệ thêm thủ công.
- Có thể thêm quan hệ thủ công. Bấm ảnh đại diện để xem ảnh nhân vật, số câu thoại và danh sách quan hệ. Có thể chọn ảnh từ các ứng viên.
- Công tắc **Kết xuất bằng engine (thử nghiệm)** dùng chung với sơ đồ cốt truyện. Khi bật, ảnh nhân vật được kết xuất trong môi trường cô lập của engine. Chỉ bật cho trò chơi đáng tin cậy. Nếu gặp lỗi, hãy tắt công tắc.

## 11. Xuất trò chơi

Khi nhận diện được tên mặc định dùng lúc để trống, trò chơi chỉ dịch tên đó và giữ nguyên tên người chơi tự nhập. Dịch tên mặc định rồi xuất lại. Với bản lưu cũ không ghi nhận lựa chọn, tên tự nhập trùng hoàn toàn với tên mặc định cũng có thể hiển thị dưới dạng bản dịch.

- **ZIP giữ cấu trúc gốc**　Nếu thành công, tệp trùng tên sẽ bị thay thế.
- **Đóng gói theo nền tảng**　Chọn ít nhất một nền tảng (PC / macOS / Android). Giữ riêng các gói theo đợt và nền tảng.
- **Kiểm tra trước khi xuất → Xem trước bản xuất**　Tự động sửa có thể thay đổi bản dịch và phát sinh phí mô hình.

Khi xuất cho Android, quá trình tải được tính vào tiến trình tổng thể. Dung lượng đã truyền hiển thị phía trên thanh tiến trình. Nếu chưa biết tổng dung lượng, chỉ dung lượng tải xuống đo được sẽ hiển thị, không có tỷ lệ phần trăm. Khi sao chép, đóng gói và kiểm tra tài nguyên APK, lượng dữ liệu đã xử lý hiển thị phía trên cùng một thanh tiến trình. Khi ký và kiểm tra chữ ký, thời gian đã trôi qua hiển thị theo giây.

Giải nén toàn bộ tệp ZIP Android và cài APK theo README.txt. Khi mở lần đầu, hãy chọn thư mục hoặc chọn tất cả các tệp .rtdata cùng lúc. Hướng dẫn cài đặt và lời nhắc chọn các phần trong ứng dụng dùng ngôn ngữ đích của dự án. Trình chọn tệp hệ thống dùng ngôn ngữ của thiết bị.

![Xuất trò chơi](../screenshots/06-export.png)

**Sửa xung đột tên trùng** · Đã chọn → Dịch lại bằng AI → Xác nhận → Lưu

Chỉ tạo bản nháp, có thể mất phí

Hãy sửa từng mục các biến hoặc thẻ hỏng. Nếu không, những mục đó sẽ giữ nguyên văn bản gốc khi xuất. Nếu bản dịch xung đột với thuật ngữ hoặc tên người trùng tên, bản dịch của mục được ưu tiên.

Kiểm tra bản dịch → Tên nhân vật / Chuỗi giao diện / Hội thoại → Sửa bản dịch → Lưu

Văn bản gốc: `%dHP` · Lỗi `HP` · Sửa bản dịch `%d HP`

### Cách chuyển ngôn ngữ

- **Ngôn ngữ đích mặc định:** mở trò chơi lần đầu bằng ngôn ngữ đã chọn, không thêm nút.
- **Nút nổi:** thêm lối chuyển ngôn ngữ ở góc trên bên trái của menu chính và màn hình cài đặt, không đụng vào giao diện của trò chơi. Vị trí sau khi kéo sẽ được ghi nhớ.
- **Nút tích hợp:** thêm nút vào giao diện cài đặt của trò chơi. Nếu không tìm thấy vị trí có thể chèn, tùy chọn này bị tắt.
- Nếu trò chơi đã có nút chuyển ngôn ngữ riêng thì không thể chọn ngôn ngữ đích mặc định hay nút nổi. Hãy kiểm tra xem menu gốc có chuyển được sang bản dịch mới không.

Dự án tạo trên macOS có thể chọn **Đóng gói kèm ứng dụng macOS** (mặc định bật). Khi bật, sau khi giải nén sẽ có tệp `.app` bấm là chạy. Khi tắt, gói chỉ chứa dự án trò chơi giống bản PC.

### Bắt đầu xuất

1. Điền bản dịch hội thoại và chuỗi.
2. Ghi khối ghi đè tên nhân vật bằng `translate python`.
3. Thêm ánh xạ phông chữ cho bản dịch theo **Cấu hình phông chữ**.
4. Thêm lối chuyển ngôn ngữ theo cách đã chọn.

Khi xuất, chương trình sẽ kiểm tra lỗi biên dịch. Tính năng tự sửa có thể gọi mô hình, viết lại bản dịch hoặc bỏ qua văn bản nhúng có lỗi. Nếu vẫn thất bại, hãy dựa vào nhật ký tác vụ để kiểm tra tập lệnh tương ứng.

Các tệp `.rpy` sinh ra khi dịch ngược được loại bỏ để gói dùng bytecode gốc. Engine tự biên dịch tệp dịch khi chạy lần đầu. Gói xuất từ dự án cũ thiếu bản sao lưu bytecode gốc sẽ chứa bytecode do SDK biên dịch lại. Trang xuất và nhật ký tác vụ sẽ báo trường hợp này.

**ZIP giữ cấu trúc gốc**　Tệp zip hoàn chỉnh nằm ở `exports/<project>/<project>-translated.zip`. Giải nén ra là chạy được; trên trang xuất, nút **Mở thư mục xuất** dẫn thẳng tới đó.

Hãy xem trước ví dụ ngôn ngữ đích và cảnh báo thiếu ký tự. Bản xem trước chỉ lấy mẫu một số ký tự. Sau khi xuất, hãy kiểm tra ngắt dòng, bố cục từ phải sang trái, nối chữ, chữ bị cắt trong menu và chuyển về bản gốc ngay trong trò chơi.

## 12. Cập nhật phiên bản và sửa dự án

### Cập nhật phiên bản trò chơi

Lưu các thay đổi, đóng thẻ dự án rồi tìm dự án trong thư viện trên Trang chủ.

Chọn thư mục hoặc tệp ZIP của phiên bản mới. Ứng dụng giữ bản dịch, tên nhân vật, thuật ngữ và hướng dẫn văn phong. Mục có văn bản gốc trùng khớp được kế thừa bản dịch. Hãy dịch các mục mới hoặc đã thay đổi. Ứng dụng tự động sao lưu trước khi cập nhật để có thể quay về trạng thái cũ.

Bạn có thể cập nhật bằng bản phát hành của cùng trò chơi trên nền tảng khác. Hãy kiểm tra gói dự án trước khi chia sẻ vì gói vẫn lưu các câu gốc đã bị xóa và bản dịch của chúng. Bản dịch chỉ tự động khôi phục khi câu gốc xuất hiện lại trong cùng đơn vị kịch bản, cùng lớp ngôn ngữ và chỉ có một kết quả khớp.

Quản lý dự án → Báo cáo cập nhật

### Nâng cấp và quay về phiên bản trước

Trước khi nâng cấp phần mềm, hãy xuất gói dự án, dừng dịch vụ chạy nền rồi sao chép toàn bộ thư mục dữ liệu. Cất riêng bản sao lưu của trò chơi gốc. Khi quay về phiên bản trước, hãy mở bản sao trước khi nâng cấp bằng phiên bản cũ và lưu riêng các bản dịch tạo bằng phiên bản mới.

Bạn có thể chọn ngôn ngữ cài đặt. Lần đầu, mặc định là ngôn ngữ hiển thị của Windows hoặc tiếng Anh nếu không hỗ trợ ngôn ngữ đó. Khi cập nhật, trình cài đặt đề xuất lựa chọn trước đó. Trình gỡ cài đặt dùng ngôn ngữ cài đặt. Trên Windows, quá trình gỡ cài đặt mặc định giữ lại dữ liệu. Ở chế độ tương tác, bạn có thể xác nhận xóa dữ liệu ứng dụng trong thư mục hiển thị, bao gồm các dự án và bản sao lưu cục bộ. Chế độ gỡ cài đặt im lặng luôn giữ lại dữ liệu.

**Windows · v0.1.0–v0.5.16**　Trên Windows, việc gỡ cài đặt sẽ xóa toàn bộ thư mục cài đặt. Hãy lưu dữ liệu và bản sao lưu bên ngoài thư mục này.

Sau khi nâng cấp, hãy kiểm tra thư mục dữ liệu thực tế trong **Cấu hình đường dẫn**, rồi đối chiếu bản dịch, số lượng nhân vật và giới hạn mô hình. Nếu nhân vật biến mất hoặc mã lớp bản dịch chỉ khác chữ hoa và chữ thường, hãy giữ cả cơ sở dữ liệu trước và sau nâng cấp rồi tạm dừng các thao tác ghi hàng loạt.

Khi mở dự án cũ lần đầu, hãy kiểm tra ngôn ngữ đích và lớp ghi dữ liệu. Việc xác nhận ngôn ngữ chỉ ghi nhận cấu hình. Hãy xem trước các mục bị ảnh hưởng rồi mới quyết định chuyển dữ liệu, lưu trữ hay khôi phục.

### Sửa dự án

Cơ sở dữ liệu tự chuyển đổi cấu trúc khi mở dự án. Nâng cấp phần mềm thông thường không yêu cầu trò chơi gốc hoặc thao tác sửa dự án. Dự án tạo trước v0.5.12 hoặc không ghi nhận phiên bản có thể dùng bố cục tài nguyên cũ, trang tổng quan sẽ nhắc chạy thử. Nếu chưa có trò chơi gốc, bạn có thể tiếp tục dịch, xuất gói dự án để sao lưu rồi xuất trò chơi để chạy thử. Bản dịch không chứa bytecode gốc hoặc bố cục gói tài nguyên chưa được sao lưu.

Nếu trò chơi xuất ra chạy lỗi, hãy dùng **Sửa dự án** từ trang quản lý hoặc tổng quan. Ưu tiên bản sao lưu đã liên kết, hoặc chọn thư mục hay ZIP của trò chơi gốc cùng phiên bản. Gói trò chơi đã dịch do công cụ xuất không dùng được để sửa. Bản dịch, tên nhân vật, thuật ngữ và hướng dẫn văn phong được kế thừa. Quy trình này dùng cùng cơ chế sao lưu và quay lui khi thất bại như cập nhật phiên bản.

## 13. Cài đặt lời nhắc

Ngôn ngữ giao diện quyết định bộ lời nhắc đang dùng. Có thể xem mẫu của ngôn ngữ khác, sao chép vào bản nháp, nhập hoặc xuất từng mẫu và xem lịch sử theo ngôn ngữ. Trước khi lưu, hãy kiểm tra ngôn ngữ đang chỉnh và phạm vi áp dụng. Quy tắc ngôn ngữ đích được dùng chung giữa các ngôn ngữ giao diện. Đổi ngôn ngữ giao diện vẫn giữ nguyên các mẫu tùy chỉnh hiện có.

`[[target_language]]` chèn ngôn ngữ đích của dự án. `[[target_language_rules]]` chèn quy tắc riêng của ngôn ngữ đó. Trong nhóm quy tắc ngôn ngữ, có thể tìm, sửa, so sánh hoặc khôi phục từng quy tắc. Đổi ngôn ngữ trong bản xem trước ngoại tuyến chỉ tác động đến ví dụ.

Lần đầu dùng mẫu tùy chỉnh cũ thiếu biến đích, ứng dụng sẽ tạm dừng và liệt kê các biến thiếu. Có thể sửa mẫu, dùng bản sao mẫu tích hợp riêng cho dự án, xác nhận dùng tiếp mẫu cũ hoặc hủy. Nếu dùng tiếp, nội dung mẫu cũ được giữ nguyên và biến còn thiếu không được tự chèn. Hãy chạy lại thao tác sau khi lưu lựa chọn. Nếu nội dung hoặc nguồn mẫu thay đổi, có thể cần xác nhận lại.

Tác vụ theo lịch lấy quy tắc từ dự án của tác vụ. Nếu mẫu chưa xác nhận, lần chạy đó sẽ không gửi yêu cầu mô hình. Hãy xem trạng thái lần gần nhất trong **Trung tâm tác vụ**, mở dự án tương ứng rồi khởi chạy thủ công để kiểm tra mẫu.

- **Mẫu nghiệp vụ** có thể sửa trực tiếp. Nên đặt chỉ dẫn cố định và định dạng đầu ra trước tài liệu tham khảo và văn bản gốc.
- **Mẫu giao thức** yêu cầu mở khóa chỉnh sửa nâng cao. Nếu thiếu biến bắt buộc hoặc dấu cố định, hãy sửa theo cảnh báo trước khi lưu.
- **Quy tắc chỉ đọc** gồm công cụ gửi bản dịch theo lô như `submit_translations`, công cụ rà soát chuyên sâu, bảo vệ ký hiệu tên nhân vật và kiểm tra kết nối. Những quy tắc này không thể bị ghi đè qua nhập hoặc khôi phục mặc định.

Bản xem trước yêu cầu hiển thị thông điệp và công cụ với dữ liệu mẫu ngay trên máy. Không dùng văn bản trò chơi và không gọi mô hình. Dung lượng đầu vào và tiền tố chung liên tục được ước tính từ hai mẫu. Xem thống kê và hóa đơn nhà cung cấp để kiểm tra bộ nhớ đệm và chi phí thực tế. Bản xem trước của câu hỏi tiếp theo bỏ qua phản hồi trung gian của mô hình.

Trước khi lưu, có thể đối chiếu nội dung tích hợp, toàn cục và dự án. JSON xuất ra có chứa bản nháp hiện tại, kể cả nội dung tùy chỉnh. Khi nhập, ứng dụng kiểm tra ID và phiên bản mẫu. Nhập và khôi phục lịch sử chỉ thay nội dung trong trình sửa. Bấm **Lưu** để áp dụng. Mỗi mẫu giữ trên máy tối đa 10 phiên bản tùy chỉnh bị thay hoặc xóa cho từng phạm vi toàn cục và dự án. Nếu một cửa sổ khác đã lưu thay đổi hoặc dự án đã chuyển, hãy xuất bản nháp trước khi tải lại.

- **Toàn cục:** áp dụng cho mọi dự án.
- **Dự án hiện tại:** có ưu tiên cao hơn. Mục nào chưa tùy chỉnh ở cấp dự án tiếp tục dùng thiết lập toàn cục.

### Dấu cố định

Thay đổi giao thức có thể ảnh hưởng đến phân tích đầu ra và bộ nhớ đệm. Hãy giữ các biến bắt buộc và dấu cố định.

- `[[x]]` chèn giá trị nguyên văn. Nếu giá trị rỗng, vị trí này để trống và văn bản xung quanh vẫn được gửi. Ví dụ `[[text]]` chèn văn bản cần xử lý.
- `[[?x]]` là đoạn tùy chọn. Nếu giá trị rỗng, ứng dụng bỏ cả đoạn và một dòng trống.
- Dòng chú thích bắt đầu bằng `#` sẽ bị loại trước khi gửi cho AI.

Dùng xuống dòng thông thường trong mẫu. Dấu giữ chỗ không điều khiển trình bày. Bấm nút giữ chỗ để chèn tại con trỏ. Xóa một dấu giữ chỗ sẽ ngừng chèn nội dung tương ứng. Hãy kiểm tra cảnh báo của bản nháp.

## 14. Nhật ký ứng dụng

Trang chủ → Cài đặt → Nhật ký ứng dụng

Tìm trong thời hạn lưu nhật ký và lọc theo từ khóa, mức độ hoặc mô-đun. Bấm sự kiện trong dòng thời gian hoặc danh sách để xem chi tiết. Bật theo dõi nhật ký mới nhất để tự làm mới.

Nhật ký ứng dụng được lưu theo ngày trên máy, mặc định 30 ngày.

Rút ngắn thời hạn sẽ xóa vĩnh viễn nhật ký đã quá hạn.

Trong cài đặt nhật ký, có thể xem thư mục, xuất gói chẩn đoán đã loại thông tin nhạy cảm hoặc bật tạm nhật ký chi tiết. Chế độ chi tiết tự tắt khi khởi động lại dịch vụ. Nhật ký yêu cầu mô hình được quản lý riêng.

Trong dòng thời gian của cả hai loại nhật ký, có thể dùng con lăn để thu phóng, kéo để di chuyển hoặc giữ Shift khi cuộn. Dùng phím mũi tên để chọn sự kiện và nút định vị để trở lại mục đã chọn.

`logs/` · `app.log`

## 15. Tác vụ theo lịch

Tạo lịch trong mục **Trang chủ → Quy trình → Tác vụ theo lịch** trên thanh bên. Có thể đặt cùng tham số như khi chạy trực tiếp, ví dụ phạm vi dịch, chế độ xử lý tên hoặc tùy chọn xuất, đồng thời chỉ định **dự án đích**. Đến giờ, ứng dụng tự dựng tài nguyên và chạy riêng cho dự án đó, không phụ thuộc vào dự án đang mở trên giao diện.

Khi đổi tên dự án, các lịch chạy sẽ dùng tên dự án mới và tạm dừng. Bạn có thể bật lại sau khi kiểm tra. Khi xóa dự án, các lịch cũ hết hiệu lực. Dự án mới có cùng tên cũng không kế thừa các lịch đó.

- **Đếm ngược:** đặt độ trễ theo phút, giờ hoặc ngày. Lịch tự tắt sau một lần chạy.
- **Thời điểm:** chạy một lần vào giờ đã định hoặc lặp hằng ngày.
- **Khung giờ:** bắt đầu trong khoảng giờ mỗi ngày, có thể qua nửa đêm như `23:00–05:00`. Khi hết khung giờ, ứng dụng yêu cầu dừng tác vụ đang chạy sau khi hoàn tất lô hiện tại. Có thể chọn chạy một lần hoặc lặp hằng ngày.

- Các lượt bị lỡ khi quá thời điểm hoặc hết khung giờ **không được chạy bù** (máy chưa bật hoặc dịch vụ chưa chạy thì bỏ qua).
- Tác vụ đã kích hoạt xuất hiện trong **Trung tâm tác vụ**. Tiến độ, lỗi và xác nhận đều xử lý ở đó. Tác vụ cần quyết định thủ công, như rà soát văn bản nhúng, sẽ tạm dừng ở trạng thái **Chờ xác nhận**.
- Bạn có thể lên lịch cho 15 loại tác vụ. Tính năng tự động quét văn bản nhúng chỉ dùng quy tắc cục bộ, không gọi mô hình và không cần xác nhận. Tác vụ kiểm tra chỉ áp dụng cho bản sao lưu trò chơi gốc đã liên kết với dự án đích.
- Các loại tác vụ được hỗ trợ: dịch theo lô hội thoại/giao diện, dịch tên và phân tích nhân vật riêng lẻ hoặc kết hợp, xuất trò chơi, trích xuất văn bản nhúng, dựng lại vị trí văn bản giao diện, dựng sơ đồ cốt truyện/quan hệ, xuất gói dự án và thử lại các mục thất bại.

Tác vụ theo lịch lấy quy tắc từ dự án của tác vụ. Nếu một mẫu lời nhắc chưa được xác nhận, lần chạy đó sẽ không gửi yêu cầu mô hình. Hãy xem trạng thái lần gần nhất trong **Trung tâm tác vụ**, mở đúng dự án rồi chạy thao tác tương ứng để kiểm tra mẫu.

Sau khi đóng trình duyệt, các tác vụ vẫn tiếp tục miễn là dịch vụ chạy nền còn hoạt động. Mở lại giao diện để xem tiến độ. Dừng dịch vụ sẽ làm gián đoạn các tác vụ.

Sau khi xảy ra lỗi hoặc gián đoạn, trước tiên hãy kiểm tra tác vụ gốc trong **Trung tâm tác vụ**. Nếu có thể thử lại, ứng dụng chỉ xử lý các mục chưa hoàn tất trong phạm vi ban đầu. Nếu không xác định được phạm vi, hãy quay lại trang gốc để chọn lại. Yêu cầu đã gửi vẫn có thể bị tính phí.

## 16. Kết nối MCP

![Kết nối MCP](../screenshots/12-mcp.png)

Bật **Kết nối MCP** trong trang cài đặt. Endpoint có dạng:

```
http://127.0.0.1:7861/mcp/
```

Biến môi trường `PORT` xác định cổng ưu tiên của dịch vụ cục bộ (mặc định là 7861). MCP dùng cổng mà dịch vụ cục bộ đang thực sự sử dụng. Nếu địa chỉ thay đổi, hãy sao chép URL mới của MCP bằng một lần nhấp trong phần cài đặt rồi cập nhật URL trong các ứng dụng khách bên ngoài.

Ứng dụng khách MCP chung: chọn transport **Streamable HTTP**, điền URL bằng địa chỉ hiện tại trong phần cài đặt. Nếu đã đặt token, thêm tiêu đề yêu cầu `Authorization: Bearer <token>`.

```sh
claude mcp add --transport http renpy http://127.0.0.1:7861/mcp/
```

### Phạm vi công cụ

Bộ chọn lọc mặc định cung cấp các công cụ quy trình cấp cao. Bộ đầy đủ bổ sung các công cụ tạo từ API. Kết nối lại ứng dụng khách sau khi đổi bộ để làm mới danh sách công cụ.

`open_project(name)` → `start_translate_texts` → `wait_job(job_id)` → `waiting_input` → `answer_job` → `wait_job(job_id)`

`failed / interrupted` → `retry_failed_texts(job_id)`

`list_texts` → `update_text(content_type, item_id, translated_text, expected_revision, source_version, expected_translation, tl_language)`

### Quy trình tác vụ dài

1. Gọi công cụ `start_*` để nhận `{job_id}`.
2. Gọi `wait_job(job_id)` để chờ. Mặc định mỗi lần chờ tối đa 60 giây và có thể chờ tiếp.
3. Nếu tác vụ trả về `waiting_input`, chẳng hạn khi phát hiện bản dịch có sẵn hoặc cần rà soát văn bản nhúng, dùng `question.type` để xác định cấu trúc câu trả lời. Gửi bằng `answer_job` rồi gọi lại `wait_job` với cùng mã tác vụ.
4. `succeeded` → `result` → `path` / `download_url`

### Thao tác có rủi ro và bảo mật

- Xóa dự án và nhập ghi đè yêu cầu `confirm=true`. Công cụ sẽ từ chối và giải thích hậu quả nếu thiếu xác nhận.
- Endpoint MCP chỉ lắng nghe trên máy cục bộ. Mã thông báo tùy chọn chỉ bảo vệ `/mcp`. Giao diện web và tiến trình cục bộ vẫn có thể truy cập trực tiếp `/api`.
- Nếu đã đặt mã thông báo, yêu cầu thiếu Bearer hợp lệ sẽ nhận 401. Yêu cầu tới MCP có tiêu đề Origin của trình duyệt đều bị từ chối.

## 17. Phông chữ trong ứng dụng

Ứng dụng không kèm phông chữ. Hãy thêm phông hỗ trợ ký tự của bản dịch và được phép phân phối.

- Danh sách hiển thị toàn bộ phông trong ứng dụng: tên, định dạng, dung lượng và vị trí. Bản xem trước của từng phông hệ thống dùng văn bản mẫu theo ngôn ngữ giao diện hiện tại của ứng dụng.
- **Thêm phông**: chọn tệp `.ttf`, `.otf`, `.ttc` trên máy, có thể chọn nhiều tệp cùng lúc. Phông được lưu vào thư mục `fonts` trong thư mục dữ liệu.
- **Xóa**: chỉ xóa được phông trong thư mục dữ liệu. Nếu phông được dùng làm phông thay thế, ứng dụng liệt kê các dự án đang dùng rồi yêu cầu xác nhận trước khi xóa. Phông trong thư mục chương trình không xóa được.
- Với phông mà trình duyệt không thể hiển thị trực tiếp, gồm `.ttc`, ứng dụng sẽ thử xem trước bằng ảnh từ engine. Không đảm bảo hiển thị mọi ký tự của phông. Các phông này vẫn có thể dùng để thay thế khi xuất.

Nếu ứng dụng không có phông nào, tác vụ xuất sẽ dừng và báo lỗi.

`fonts/` · `.ttf` · `.otf` · `.ttc`

## 18. Cấu hình phông chữ

Cấu hình phông của dự án và bản xem trước khi xuất có tệp phông hiển thị đồng thời ngôn ngữ đích và ngôn ngữ giao diện, chỉ một lần nếu giống nhau. Nếu đã xác định được ngôn ngữ gốc của trò chơi và ngôn ngữ này khác cả hai ngôn ngữ trên, phần cài đặt phông chữ của dự án cũng hiển thị văn bản mẫu bằng ngôn ngữ gốc. Bản xem trước chỉ hiển thị một số ký tự. Kiểm tra ví dụ và cảnh báo thiếu ký tự trước. Sau khi xuất, hãy kiểm tra nối chữ, ngắt dòng, bố cục từ phải sang trái, chữ bị cắt trong menu và chuyển về bản gốc ngay trong trò chơi.

Ở đây bạn quyết định mỗi phông của trò chơi sẽ đổi thành gì khi xuất. Cấu hình lưu trong dự án và chỉ có hiệu lực sau khi xuất lại.

- **Phông thay thế mặc định**: mỗi phông được nhận diện đều đổi thành phông này khi xuất.
- **Phông đã nhận diện**: đến từ ba nơi — phông tích hợp của engine, tệp phông trong thư mục trò chơi và phông trong gói tài nguyên. Mỗi dòng hiển thị bản xem trước phông gốc, lựa chọn thay thế và bản xem trước sau khi thay.
- Có thể chọn riêng cho từng phông một trong ba cách sau.
- **Theo phông mặc định**: dùng phông thay thế mặc định ở trên.
- **Không thay thế**: giữ phông gốc của trò chơi, phù hợp khi phông đó đã có đủ ký tự cần dùng.
- **Chọn phông riêng**: đổi sang một phông khác đã thêm vào ứng dụng.
- Nếu cách ghi phông trong tập lệnh khác tên tệp, ví dụ khác chữ hoa/thường hoặc có dấu gạch chéo đầu đường dẫn, xuất vẫn thay đúng.

Nếu thiếu tệp để xem trước, trang sẽ báo. Với phông mà trình duyệt không thể đọc trực tiếp, gồm `.ttc`, ứng dụng sẽ thử xem trước bằng ảnh từ engine nhưng không đảm bảo hiển thị mọi ký tự của phông. Việc thay phông không bị ảnh hưởng.

## 19. Thống kê mức sử dụng

Trang chủ → Cài đặt → Thống kê mức sử dụng

Tự động làm mới giữ nguyên trang, thứ tự sắp xếp và vị trí cuộn. Báo cáo liệt kê các đơn giá xác định được là còn thiếu và số yêu cầu bị ảnh hưởng theo từng đơn giá.

Chọn ngày bắt đầu và kết thúc rồi lọc theo dự án, nhà cung cấp, mô hình, tác vụ hoặc trạng thái. Xem xu hướng theo giờ, ngày, tháng hoặc năm. Có thể dùng màu để phân biệt mô hình, loại token hoặc dự án. Di chuột để xem lượng dùng từng loại và bấm cột để xem chi tiết khung giờ đó.

Dòng thời gian của **Nhật ký yêu cầu** hiển thị các bản ghi còn lưu trong phạm vi lọc. Bấm một sự kiện hoặc hàng để xem yêu cầu, phản hồi, số token và thời gian xử lý. Bật theo dõi bản ghi mới để cập nhật tự động. Khi chọn một mục thủ công, chế độ theo dõi sẽ tạm dừng.

Bản ghi gọi mô hình được lưu trong `app.db` trên máy.

Số token đầu vào được chia thành đầu vào thông thường, phần đọc bộ nhớ đệm và phần ghi bộ nhớ đệm. Phần chưa xác định loại được ghi là đầu vào chưa phân loại. Chỉ số nhà cung cấp chưa báo được ghi là chưa biết.

Trong **Cấu hình giá**, chọn đơn vị tiền tệ rồi nhập giá trên mỗi triệu token cho bốn loại là đầu vào thông thường, đọc bộ nhớ đệm, ghi bộ nhớ đệm và đầu ra. Ô trống nghĩa là chưa biết giá. Giá trị 0 chỉ có nghĩa là loại token đó miễn phí. Thống kê tách riêng theo đơn vị tiền tệ.

Giá theo khung giờ có thể dùng giờ địa phương của yêu cầu hoặc độ lệch UTC cố định. Khung giờ có thể qua nửa đêm, tính cả phút bắt đầu và loại phút kết thúc. Các khung giờ không được chồng lên nhau. Ngoài khung giờ áp dụng đơn giá mặc định. Giữ nguyên chi phí cũ nếu dữ liệu thời gian của bản ghi quá thô để xác định giá.

Đơn giá có hiệu lực với các yêu cầu gửi sau khi lưu. Sau khi chọn **Ghi đè chi phí lịch sử** và xác nhận, ứng dụng chỉ tính lại những bản ghi có đủ dữ liệu để tính giá chính xác cho cấu hình, endpoint và mô hình hiện tại. Bản ghi không xác định được chi phí giữ nguyên giá trị trước đó. Dữ liệu tính giá ban đầu vẫn được lưu. Hãy đặt lại đơn giá khi đổi nhà cung cấp hoặc địa chỉ API.

Chi tiết của khoảng 500 yêu cầu gần nhất có thể chứa văn bản gốc và bản dịch, hãy cẩn thận khi chia sẻ. Xóa chi tiết sẽ xóa yêu cầu và phản hồi của mọi dự án, đồng thời giữ lại số liệu sử dụng tổng hợp.

`data/app.db`

**Trang chủ → Cài đặt → Thống kê mức sử dụng → Hạn mức và ngân sách · Chỉ truy cập cục bộ**

- **Giới hạn chung về số yêu cầu đồng thời · RPM · TPM** Mọi dự án dùng chung hạn mức. RPM giới hạn số yêu cầu và TPM giới hạn số token mỗi phút. 0 là không giới hạn.
- **Giới hạn chi phí hằng ngày** Cảnh báo ngân sách chỉ nhắc nhở. Ngân sách nghiêm ngặt chặn yêu cầu nếu không đủ số dư, thiếu đơn giá hoặc chưa xác minh mức phí tối đa. Đặt giới hạn hằng ngày theo loại tiền và độ lệch UTC. Trước mỗi lần gửi, kể cả thử lại, ngân sách nghiêm ngặt giữ trước chi phí tối đa của đầu vào và đầu ra tính phí. Yêu cầu cũng bị chặn nếu loại tiền không được áp dụng hoặc chưa rõ số dư.
- **Giới hạn đầu vào tính phí theo mô hình (Token)** Nhập giới hạn mỗi yêu cầu đã xác minh với nhà cung cấp, gồm cả tin nhắn, công cụ và bộ nhớ đệm.
- **Chờ kiểm tra → Xác minh chi phí** Dựa vào hóa đơn của nhà cung cấp. Không nhập 0 khi chưa biết chi phí. Không nhập khóa hoặc nội dung tin nhắn. Nếu vượt số tiền đã giữ, hãy xác minh chi phí trong “Đã quyết toán” trước khi gửi yêu cầu khác.

> Sau khi nâng cấp từ v0.5.16, bạn vẫn xem được chi tiết các yêu cầu cũ đã lưu nhưng chúng không được tính vào tổng mức sử dụng. Hãy đối chiếu chi phí trước đây với hóa đơn của nhà cung cấp.

## 20. Tùy chọn

Trong Tùy chọn có các mục Giới thiệu và Kiểm tra cập nhật.

**Tùy chọn → Dịch vụ LAN** · Mặc định tắt. Sau khi bật, kết nối qua HTTPS. Chỉ bật trên mạng tin cậy. Người đăng nhập có thể sửa dự án, chạy tác vụ và dùng mô hình trả phí đã cấu hình.

Theo mặc định, dịch vụ cục bộ thử cổng 7861 trước, còn dịch vụ LAN thử cổng 7862 trước. Nếu cổng ưu tiên đang được dùng hoặc được hệ thống dành riêng, dịch vụ sẽ tự động chọn một cổng trống và hiển thị cả địa chỉ ưu tiên lẫn địa chỉ thực tế. Các thiết lập vẫn giữ nguyên. Lần khởi động tiếp theo, dịch vụ sẽ thử lại cổng ưu tiên trước. Xem địa chỉ HTTPS hiện tại trong phần cài đặt dịch vụ LAN.

Nếu địa chỉ cũ không còn hoạt động sau khi đổi mạng, hãy xác nhận địa chỉ IPv4 cục bộ được đề xuất rồi nhấp vào «Áp dụng». Để trống trường mật khẩu để giữ nguyên mật khẩu hiện tại.

- Cho phép truy cập LAN → LAN IPv4 → Cổng (7862) → Mật khẩu (Ít nhất 12 ký tự) → Áp dụng
- `https://192.168.1.10:7862` · Tên đăng nhập `rt` · Kiểm tra dấu vân tay SHA-256 của chứng chỉ tự ký trước khi đăng nhập.
- Do biến môi trường quản lý · `RT_LAN_ENABLED=1` · `RT_LAN_HOST=192.168.1.10` · `RT_LAN_PORT=7862` · `RT_LAN_PASSWORD` (Ít nhất 12 ký tự)
- **Chọn tệp** · ZIP / APK / XAPK / APKS / OBB / RPA
  - `localhost` + Đường dẫn → Đọc trực tiếp không cần tải lên. Chọn gói chính và các phần cùng lúc.
  - LAN → HTTPS

Ngôn ngữ ứng dụng mặc định theo hệ thống. Thiết lập này áp dụng cho giao diện, bộ lời nhắc và phần phân tích tạo mới. Ngôn ngữ đích mặc định của dự án mới theo ngôn ngữ ứng dụng và có thể chọn lại trong tùy chọn hoặc lúc tạo dự án. Khi đổi ngôn ngữ giao diện, các dự án hiện có giữ ngôn ngữ đích đã chọn. Bản dịch, phân tích cũ và tác vụ đang chạy được giữ. Lần kích hoạt tiếp theo của tác vụ theo lịch dùng ngôn ngữ ứng dụng lúc đó.

Tùy chọn được lưu tự động. Nếu lưu thất bại, bấm **Thử lưu lại**. Di chuyển thư mục dữ liệu cần xác nhận riêng.

Đổi số ngày giữ nhật ký trong **Nhật ký ứng dụng → Cài đặt nhật ký**.

Nếu nâng cấp trên hệ thống dùng ngôn ngữ khác tiếng Trung, hãy kiểm tra ngôn ngữ ứng dụng. Mẫu tùy chỉnh tiếng Trung giản thể cũ vẫn nằm trong nhóm tiếng Trung giản thể. Có thể chọn lại ngôn ngữ đó hoặc sao chép mẫu sang bản nháp của ngôn ngữ hiện tại, kiểm tra rồi lưu.

Sau khi nâng cấp, có thể giữ cấu hình cũ hoặc mở trình hướng dẫn thiết lập. Giữ cấu hình cũ sẽ không bật tự động sao lưu trò chơi gốc.

## 21. Ngôn ngữ dự án

Khi mở dự án cũ lần đầu, hãy kiểm tra ngôn ngữ đích và lớp ghi đang hoạt động. Xác nhận ngôn ngữ chỉ ghi nhận lựa chọn. Hãy xem trước phạm vi rồi quyết định chuyển, lưu trữ hay khôi phục các mục. Khi gặp lớp dịch chưa nhận diện được, hãy sao lưu và đối chiếu ngôn ngữ của bản dịch hiện có.

Sửa kết quả nhận diện chỉ tác động đến ngôn ngữ nguồn. Cập nhật phiên bản, sửa dự án và nhập gói tiếp tục dùng ngôn ngữ đích của dự án. Nhập bản dịch từ dự án khác yêu cầu cùng ngôn ngữ đích, kể cả phân biệt tiếng Trung giản thể và phồn thể.

### Chế độ ngôn ngữ nguồn

Chọn **Tự động nhận diện**, **Chỉ định thủ công** hoặc **Chưa biết (thận trọng)**.

Nhận diện lại chỉ cập nhật kết quả và bằng chứng của quá trình nhận diện ngoại tuyến. Ngôn ngữ đã khóa và các chỉnh sửa thủ công được giữ. Hãy xem trước tác động khi đổi chế độ hoặc đổi ngôn ngữ.

Thiết lập từng dòng có ưu tiên cao nhất, tiếp đến là thiết lập thủ công cho tệp hoặc cảnh, rồi thiết lập dự án hoặc nhận diện tự động cục bộ.

### Lớp ghi đang hoạt động

Lớp đang hoạt động phân biệt chữ hoa và chữ thường. Có thể xem và chuyển dữ liệu từ lớp cũ chỉ đọc. Xem trước được việc lưu trữ và khôi phục các lớp không hoạt động.

- Chỉ bổ sung mục chưa dịch vào lớp đang hoạt động. Bản dịch hiện có và liên kết thủ công được giữ. Các mục chỉ có ở lớp nguồn và tệp ở lớp không thuộc ngôn ngữ đích được giữ ở chế độ chỉ đọc.
- Lưu trữ chỉ chuyển các dòng đã xác nhận của lớp không hoạt động ra khỏi bảng chính và lưu ảnh chụp đầy đủ để khôi phục. Lớp đang hoạt động được giữ. Quét lại thông thường không lưu trữ mục nào.
- Khôi phục theo ảnh chụp của lô để lấy lại ID, mẫu, bản dịch, xác nhận thủ công và tham chiếu liên kết. Dữ liệu thêm sau đó được giữ.

`game/tl/chinese/` · `game/tl/tchinese/`

## 22. Tổng quan dự án

Mở Trung tâm tác vụ từ thanh bên của Trang chủ. Đổi chủ đề trên thanh thẻ, xem phiên bản và kiểm tra cập nhật trong Tùy chọn.

Từ phần kiểm tra trước khi dịch, mở mục rà soát liên kết tên hoặc rà soát văn bản nhúng.

Trước tiên, hãy kiểm tra tên nhân vật, thuật ngữ và văn phong, rồi dịch giao diện và lời thoại theo từng đợt. Kiểm tra phông chữ, biến và thẻ trước khi xuất. Giải nén trò chơi đã xuất rồi chạy thử để kiểm tra menu, bản lưu và các nhánh cốt truyện.

### Trung tâm tác vụ

Trong dự án, hãy mở Trung tâm tác vụ từ thanh trên cùng. Thanh bên của dự án không có mục này. Các tác vụ nền vẫn tiếp tục khi bạn quay lại Trang chủ hoặc đóng thẻ dự án.

Các tác vụ cũ xác định được thuộc dự án nào sẽ hiển thị ở chế độ chỉ đọc trong dự án đó. Với những bản ghi không xác định được dự án, bạn có thể xem chúng trong Trung tâm tác vụ trên Trang chủ.

Với các bước đo được, lượng đã xử lý và tổng lượng hiển thị phía trên thanh tiến độ chung, ví dụ `12/30` hoặc `80/200 MiB`.

Nhật ký dưới thanh tiến trình hiển thị các giai đoạn, lô và kết quả kèm thời gian. Ứng dụng từ chối cả tác vụ mới lẫn chỉnh sửa thông thường nếu có xung đột với tác vụ đang chạy. Trong lúc mô hình dịch, bạn vẫn có thể lưu bản dịch thủ công. Các thao tác gây mất dữ liệu như xóa hàng loạt bản dịch liên quan sẽ bị chặn. Hãy thử lại khi tác vụ hiện tại kết thúc.

Mở lại giao diện để xem tiến độ hoặc xử lý mục đang chờ xác nhận. Khi đóng trình duyệt, tác vụ vẫn tiếp tục nếu dịch vụ nền còn chạy. Dừng dịch vụ sẽ làm gián đoạn tác vụ.

Nếu gặp lỗi hoặc gián đoạn, hãy kiểm tra tác vụ gốc. Khi có thể thử lại, ứng dụng chỉ xử lý các mục chưa hoàn tất trong phạm vi ban đầu. Nếu không xác nhận được phạm vi, hãy trở về trang gốc và chọn lại các mục còn thiếu. Yêu cầu đã gửi vẫn có thể bị tính phí.

### Thống kê mức sử dụng

Bản ghi mô hình nằm trong `data/app.db` trên máy. Chi tiết khoảng 500 yêu cầu gần nhất có thể chứa văn bản trò chơi và bản dịch. Hãy xem kỹ trước khi chia sẻ. Xóa chi tiết sẽ xóa yêu cầu và phản hồi của mọi dự án, nhưng giữ số liệu sử dụng tổng hợp.

### Câu hỏi thường gặp

- **Nâng cấp xong nhưng danh sách dự án trống.** Kiểm tra thư mục dữ liệu và ổ đĩa ngoài trong **Cấu hình đường dẫn**. Giữ cả thư mục cũ lẫn mới, tìm đúng vị trí dự án trước khi di chuyển. Không dùng thư mục trống để ghi đè dữ liệu cũ.
- **Đã dịch nhưng trò chơi xuất ra vẫn hiện văn bản gốc.** Trong **Ngôn ngữ dự án**, so sánh lớp đang hoạt động với mã ngôn ngữ trong tập lệnh, kể cả chữ hoa và chữ thường. Kiểm tra mục chưa định vị được và cảnh báo về biến hoặc thẻ. Hãy sao lưu và xem trước các mục bị ảnh hưởng để tránh trả phí dịch lại.
- **Tác vụ cũ không có nút thử lại.** Điều này có thể xảy ra khi thiếu phạm vi tác vụ gốc, nội dung dự án đã thay đổi hoặc không còn mục cần xử lý. Kiểm tra kết quả đã lưu rồi về trang gốc để chọn những mục vẫn cần dịch.
