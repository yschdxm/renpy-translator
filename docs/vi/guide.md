# Công cụ dịch game Ren'Py · Hướng dẫn sử dụng

[README](README.md) · [Tải xuống](https://github.com/yschdxm/renpy-translator/releases) · [简体中文 / Languages](../使用说明.md)

Dùng công cụ dịch Ren'Py để nhập thư mục trò chơi hoặc tệp ZIP vào dự án cục bộ, soát lại bản dịch rồi xuất một bản sao của trò chơi để kiểm thử.

> Chỉ nhập trò chơi từ nguồn đáng tin cậy mà bạn được phép xử lý. Yêu cầu gửi đến mô hình có thể chứa văn bản gốc, bản dịch và ngữ cảnh, đồng thời có thể phát sinh chi phí. Hãy dịch thử một đoạn ngắn trước.

Cấu hình mô hình → Quản lý dự án → Tên và nhân vật → Chuỗi giao diện → Hội thoại → Cấu hình phông chữ → Xuất trò chơi

## 1. Cấu hình mô hình

![Cấu hình mô hình](../screenshots/07-settings.png)

Chọn nhà cung cấp hoặc thiết lập API tương thích của riêng bạn, nhập khóa và ID mô hình, rồi kiểm tra kích thước cửa sổ ngữ cảnh và độ dài đầu ra tối đa. Kiểm tra kết nối, lưu và kích hoạt cấu hình.

Cấu hình đang hoạt động áp dụng cho mọi dự án. Thao tác lấy danh sách mô hình chỉ truy vấn danh mục. Hãy nhập giới hạn theo thông số thực tế của dịch vụ. Token dùng để suy luận có thể tính vào hạn mức đầu ra. Nếu độ dài đầu ra tối đa bị bỏ trống sau khi nâng cấp, hãy nhập lại.

Trong phần cài đặt nâng cao, bạn có thể điều chỉnh nhiệt độ và chế độ suy luận. Bộ nhớ đệm tường minh mặc định bị tắt và chỉ dùng được với một số tổ hợp địa chỉ dịch vụ và mô hình. Việc ghi hoặc lưu dữ liệu trong bộ nhớ đệm có thể mất phí.

`1 K = 1,024 Tokens` · `1 M = 1,048,576 Tokens`

## 2. Cấu hình đường dẫn

![Cấu hình đường dẫn](../screenshots/11-paths.png)

Chương trình tìm SDK theo phiên bản engine và thử tải xuống nếu thiếu. Hãy xem nhật ký tác vụ nếu chương trình dùng phiên bản thay thế. Trước khi di chuyển dữ liệu, hãy đợi các tác vụ kết thúc rồi chọn một thư mục trống. Đừng đóng chương trình trong khi di chuyển.

`tools/` · `projects/` · `config/` · `data/` · `fonts/` · `backups/` · `exports/`

Trước khi nâng cấp phần mềm, hãy xuất gói dự án, dừng dịch vụ chạy nền rồi sao chép toàn bộ thư mục dữ liệu. Cất riêng bản sao lưu của trò chơi gốc. Khi quay về phiên bản trước, hãy mở bản sao trước khi nâng cấp bằng phiên bản cũ và lưu riêng các bản dịch tạo bằng phiên bản mới.

> Lưu bản sao lưu đầy đủ bên ngoài cả hai thư mục và chừa đủ chỗ để sao chép toàn bộ dữ liệu. Ứng dụng sao chép và kiểm tra tệp trước khi chuyển, sau đó chỉ xóa bản gốc trùng khớp. Việc cập nhật ứng dụng không yêu cầu di chuyển dữ liệu.

## 3. Quản lý dự án

![Quản lý dự án](../screenshots/01-projects.png)

Khi tạo dự án, hãy chọn một trong 41 ngôn ngữ đích. Mặc định, ngôn ngữ đích theo ngôn ngữ giao diện, nhưng bạn có thể chỉ định trong phần tùy chọn. Để dịch sang ngôn ngữ khác, hãy tạo dự án riêng từ trò chơi gốc.

Chọn thư mục trò chơi gốc có thư mục con game, tải lên tệp ZIP hoặc tạo dự án từ bản sao lưu. Nếu thiếu mã nguồn, có thể cần unrpyc. Khi phát hiện bản dịch sang ngôn ngữ đích, bạn có thể giữ bản dịch hiện có, chỉ xóa bản dịch cũ khỏi bản sao làm việc hoặc hủy thao tác.

![Quản lý dự án](../screenshots/08-new-project.png)

`.rpa` → `.rpyc` / `.rpy` → Ren'Py SDK → `game/tl/` → SQLite

Gói dự án lưu lại công việc dịch thuật, bản sao lưu của trò chơi gốc dùng để sửa lỗi hoặc tạo dự án khác, còn trò chơi đã xuất dùng để chạy thử. Ba loại này không thể thay thế cho nhau.

### Sao lưu trò chơi

Khi xóa dự án, bản sao lưu trò chơi gốc vẫn được giữ. Bạn có thể bổ sung bản sao lưu cùng phiên bản cho dự án cũ. Đổi thư mục sao lưu bên ngoài không di chuyển các bản sao lưu cũ. Hãy kiểm tra các dự án liên kết trước khi dọn dẹp.

`backups/originals/` · SHA-256

## 4. Tên và nhân vật

![Tên và nhân vật](../screenshots/02-names.png)

Hãy ưu tiên xác định tên dịch cho các nhân vật chính. Thao tác hàng loạt chỉ điền các mục còn thiếu. Tùy chọn giữ tên gốc ảnh hưởng đến văn bản đã liên kết. Xóa tên dịch sẽ gỡ các tên dịch nhập thủ công của nhân vật đã chọn, còn xóa phân tích chỉ gỡ hồ sơ nhân vật.

### Rà soát liên kết tên

Đối chiếu văn bản gốc và bản dịch để xác nhận, liên kết thủ công hoặc bỏ qua. Có thể hoàn tác các mục đã xử lý. Ô chọn ở đầu bảng rà soát chọn kết quả đã lọc trên mọi trang. Hãy kiểm tra số lượng trước khi gửi.

Trước tiên, hãy xác nhận phạm vi gửi duyệt và cách xử lý kết quả hiện có. Khi rà soát tên người, bạn có thể chỉ tạo đề xuất hoặc tự động áp dụng kết quả đáp ứng điều kiện. Việc hoàn tác một đợt xử lý vẫn giữ lại các chỉnh sửa sau đó.

> Chỉ nhập trò chơi từ nguồn đáng tin cậy mà bạn được phép xử lý. Yêu cầu gửi đến mô hình có thể chứa văn bản gốc, bản dịch và ngữ cảnh, đồng thời có thể phát sinh chi phí. Hãy dịch thử một đoạn ngắn trước.

## 5. Chuỗi giao diện

![Chuỗi giao diện](../screenshots/03-strings.png)

Tìm kiếm văn bản gốc hoặc bản dịch. Ô chọn ở đầu bảng chọn trang hiện tại. Dùng menu để chọn toàn bộ kết quả đã lọc. Dịch các mục đã chọn chỉ điền chỗ trống. Nhấp vào bản dịch để sửa và nhấn Ctrl/⌘+Enter để lưu. Kiểm tra biến và thẻ trong bản xem trước trước khi thay thế hàng loạt.

### Văn bản nhúng

Quét cục bộ không gọi mô hình. Hãy kiểm tra mã nguồn để tránh nhầm khóa dùng trong logic với văn bản hiển thị. Tính năng rà soát bằng AI sẽ gửi mã liên quan. Khi áp dụng kết quả trích xuất, ứng dụng xử lý tất cả mục đang chờ, bất kể bộ lọc hiện tại.

Sau khi xảy ra lỗi hoặc gián đoạn, trước tiên hãy kiểm tra tác vụ ban đầu trong trung tâm tác vụ. Nếu có thể thử lại, chỉ xử lý những mục chưa hoàn tất trong phạm vi ban đầu. Nếu không xác nhận được phạm vi, hãy quay lại trang ban đầu và chọn lại. Các yêu cầu đã gửi vẫn có thể bị tính phí.

## 6. Hội thoại

![Hội thoại](../screenshots/04-dialogue.png)

Lọc theo nhân vật. Trong menu thao tác khác, bạn có thể soạn hoặc tạo hướng dẫn văn phong. Chế độ chuyên sâu dùng toàn bộ tài liệu tham khảo, chế độ nhẹ giữ thuật ngữ, tên nhân vật và gợi ý dịch, còn chế độ thuần theo lô không đính kèm tài liệu tham khảo.

### Tinh chỉnh và dừng

Có thể đặt số mục tham khảo trong khoảng 0–200. Mỗi lô chỉ lấy ngữ cảnh đứng trước mục đầu tiên và tự điều chỉnh số mục. Chọn dừng sau khi hoàn thành lô hiện tại để chờ phản hồi của các yêu cầu đã gửi và lưu bản dịch hợp lệ.

Sau khi xảy ra lỗi hoặc gián đoạn, trước tiên hãy kiểm tra tác vụ ban đầu trong trung tâm tác vụ. Nếu có thể thử lại, chỉ xử lý những mục chưa hoàn tất trong phạm vi ban đầu. Nếu không xác nhận được phạm vi, hãy quay lại trang ban đầu và chọn lại. Các yêu cầu đã gửi vẫn có thể bị tính phí.

## 7. Bảng thuật ngữ

![Bảng thuật ngữ](../screenshots/05-glossary.png)

Thêm văn bản gốc, bản dịch và loại mục. Lọc theo nguồn rồi nhấp vào bản dịch để sửa. Khi chọn mục trên nhiều trang, thao tác xóa nội dung chỉ gỡ bản dịch, còn thao tác xóa mục sẽ xóa vĩnh viễn các thuật ngữ đã chọn.

Sau khi bật bảng thuật ngữ, bạn có thể tham khảo các thuật ngữ liên quan khi dịch tiếp. Việc sửa thuật ngữ không ghi đè các bản dịch hiện có.

## 8. Xuất và nhập bản dịch

Có thể xuất sang Excel, Word, TXT hoặc JSON. Khi nhập lại JSON, các mục được đối chiếu theo văn bản gốc. Với tệp Word dùng để dịch, hãy điền bản dịch theo từng dòng và giữ nguyên loại mục, phạm vi, số dòng và thứ tự. Khi nhập giữa các dự án, ngôn ngữ đích phải trùng nhau. Hãy xem trước các xung đột.

`exports/<project>/` · `.xlsx` · `.docx` · `.txt` · `.json`

Gói dự án lưu lại công việc dịch thuật, bản sao lưu của trò chơi gốc dùng để sửa lỗi hoặc tạo dự án khác, còn trò chơi đã xuất dùng để chạy thử. Ba loại này không thể thay thế cho nhau.

## 9. Sơ đồ nhánh cốt truyện

![Sơ đồ nhánh cốt truyện](../screenshots/09-story-graph.png)

Sau khi tạo sơ đồ, bạn có thể mở rộng nhánh, tìm cảnh hoặc chuyển đến kết thúc. Tạo lại sơ đồ có thể gọi mô hình lần nữa. Sơ đồ có thể bỏ sót các bước nhảy động. Tóm tắt của AI chỉ để tham khảo. Tính năng kết xuất thử nghiệm bằng engine chạy mã trò chơi, vì vậy chỉ bật cho trò chơi đáng tin cậy.

## 10. Sơ đồ quan hệ nhân vật

![Sơ đồ quan hệ nhân vật](../screenshots/10-relations.png)

Lọc theo phe hoặc xem các nhân vật cùng xuất hiện. AI có thể suy luận sai và bạn có thể thêm quan hệ thủ công. Khi tạo lại sơ đồ, các quan hệ thêm thủ công được giữ lại. Tùy chọn kết xuất bằng engine dùng chung với sơ đồ cốt truyện.

## 11. Xuất trò chơi

![Xuất trò chơi](../screenshots/06-export.png)

Hãy thêm phông chữ trước, rồi kiểm tra các mục chưa dịch và cảnh báo xuất. Tùy khả năng hỗ trợ của trò chơi, hãy chọn ngôn ngữ mặc định, nút nổi hoặc nút tích hợp. Nếu trò chơi đã có menu ngôn ngữ, hãy dùng menu gốc để kiểm tra sau khi xuất.

Hãy sửa biến hoặc thẻ bị lỗi ở từng mục. Nếu không, những mục đó sẽ giữ nguyên văn bản gốc khi xuất. Nếu bản dịch xung đột với thuật ngữ hoặc tên người trùng tên, bản dịch của mục được ưu tiên.

Khi xuất, chương trình sẽ kiểm tra lỗi biên dịch. Tính năng tự sửa có thể gọi mô hình, viết lại bản dịch hoặc bỏ qua văn bản nhúng có lỗi. Nếu vẫn thất bại, hãy dựa vào nhật ký tác vụ để kiểm tra tập lệnh tương ứng.

`exports/<project>/<project>-translated.zip`

Trước tiên, hãy kiểm tra tên nhân vật, thuật ngữ và văn phong, rồi dịch giao diện và lời thoại theo từng đợt. Kiểm tra phông chữ, biến và thẻ trước khi xuất. Giải nén trò chơi đã xuất rồi chạy thử để kiểm tra menu, bản lưu và các nhánh cốt truyện.

## 12. Cập nhật phiên bản và sửa dự án

Khi có phiên bản trò chơi mới, chọn cập nhật phiên bản, cung cấp bản gốc của phiên bản mới rồi xem báo cáo cập nhật. Bản nâng cấp phần mềm thông thường sẽ tự động chuyển đổi cơ sở dữ liệu dự án. Nếu dự án cũ gặp lỗi khi xuất, hãy dùng trò chơi gốc cùng phiên bản hoặc bản sao lưu đã liên kết để sửa. Tránh dùng gói đã xuất có bản dịch.

### Nâng cấp và quay về phiên bản trước

Trước khi nâng cấp phần mềm, hãy xuất gói dự án, dừng dịch vụ chạy nền rồi sao chép toàn bộ thư mục dữ liệu. Cất riêng bản sao lưu của trò chơi gốc. Khi quay về phiên bản trước, hãy mở bản sao trước khi nâng cấp bằng phiên bản cũ và lưu riêng các bản dịch tạo bằng phiên bản mới.

> Bạn có thể chọn ngôn ngữ cài đặt. Lần đầu, mặc định là ngôn ngữ hiển thị của Windows hoặc tiếng Anh nếu không hỗ trợ ngôn ngữ đó. Khi cập nhật, trình cài đặt đề xuất lựa chọn trước đó. Trình gỡ cài đặt dùng ngôn ngữ cài đặt. Trên Windows, quá trình gỡ cài đặt mặc định giữ lại dữ liệu. Ở chế độ tương tác, bạn có thể xác nhận xóa dữ liệu ứng dụng trong thư mục hiển thị, bao gồm các dự án và bản sao lưu cục bộ. Chế độ gỡ cài đặt im lặng luôn giữ lại dữ liệu.

**Windows · v0.1.0–v0.5.16**　Trên Windows, việc gỡ cài đặt sẽ xóa toàn bộ thư mục cài đặt. Hãy lưu dữ liệu và bản sao lưu bên ngoài thư mục này.

Khi mở dự án cũ lần đầu, hãy kiểm tra ngôn ngữ đích và lớp ghi dữ liệu. Việc xác nhận ngôn ngữ không chuyển đổi bản dịch. Hãy xem trước các mục bị ảnh hưởng rồi mới quyết định chuyển dữ liệu, lưu trữ hay khôi phục.

## 13. Cài đặt lời nhắc

Mẫu của dự án được ưu tiên hơn mẫu chung. Ngôn ngữ giao diện quyết định bộ mẫu được dùng. Nội dung tùy chỉnh cũ cho tiếng Trung giản thể vẫn nằm trong mục tiếng Trung giản thể. Nếu thiếu biến đích, hãy kiểm tra rồi xác nhận tiếp tục dùng mẫu đó hoặc chuyển sang mẫu tích hợp. Bản xem trước ngoại tuyến dùng dữ liệu mẫu tổng hợp.

`[[target_language]]` · `[[target_language_rules]]`

`[[text]]` · `[[?x]]` · `submit_translations`

## 14. Nhật ký ứng dụng

Lọc theo từ khóa, mức độ và mô-đun. Trong cài đặt nhật ký, bạn có thể xuất gói chẩn đoán đã loại thông tin nhạy cảm hoặc tạm bật nhật ký chi tiết. Nhật ký mặc định được giữ 30 ngày. Rút ngắn thời hạn sẽ xóa vĩnh viễn nhật ký đã quá hạn. Nhật ký yêu cầu gửi đến mô hình được quản lý riêng.

`logs/` · `app.log`

### Nhật ký yêu cầu

Chi tiết của khoảng 500 yêu cầu gần nhất có thể chứa văn bản gốc và bản dịch. Xóa chi tiết sẽ xóa yêu cầu và phản hồi của mọi dự án, đồng thời giữ lại số liệu sử dụng tổng hợp.

## 15. Tác vụ theo lịch

Chọn dự án và phạm vi, rồi đặt thời gian đếm ngược, thời điểm chạy hoặc khung giờ. Khung giờ có thể kéo qua nửa đêm. Khi hết khung giờ, tác vụ đang chạy sẽ bị hủy. Các lượt bị lỡ khi dịch vụ dừng sẽ không chạy bù. Nếu có mẫu chờ xác nhận, hãy kiểm tra thủ công rồi mới khởi chạy.

`23:00–05:00`

Sau khi đóng trình duyệt, các tác vụ vẫn tiếp tục miễn là dịch vụ chạy nền còn hoạt động. Mở lại giao diện để xem tiến độ. Dừng dịch vụ sẽ làm gián đoạn các tác vụ.

Sau khi xảy ra lỗi hoặc gián đoạn, trước tiên hãy kiểm tra tác vụ ban đầu trong trung tâm tác vụ. Nếu có thể thử lại, chỉ xử lý những mục chưa hoàn tất trong phạm vi ban đầu. Nếu không xác nhận được phạm vi, hãy quay lại trang ban đầu và chọn lại. Các yêu cầu đã gửi vẫn có thể bị tính phí.

## 16. Kết nối MCP

![Kết nối MCP](../screenshots/12-mcp.png)

Sau khi bật, sao chép địa chỉ endpoint thực tế và chọn Streamable HTTP trong ứng dụng khách. Kết nối lại sau khi chuyển giữa bộ công cụ chọn lọc và bộ đầy đủ. Mã thông báo chỉ bảo vệ endpoint MCP, không bảo vệ Web API cục bộ. Chỉ cho phép ứng dụng khách đáng tin cậy thao tác.

`http://127.0.0.1:7861/mcp/` · `Authorization: Bearer <token>` · `/api`

```sh
claude mcp add --transport http renpy http://127.0.0.1:7861/mcp/
```

`start_translate_texts` → `wait_job(job_id)` → `waiting_input` → `answer_job` → `wait_job(job_id)`

`succeeded` → `result` → `path` / `download_url`

## 17. Phông chữ trong ứng dụng

Hãy thêm phông chữ có đủ ký tự của ngôn ngữ đích và được phép phân phối. Có thể chọn nhiều tệp cùng lúc. Quá trình xuất sẽ dừng nếu không có phông chữ dùng được. Trước khi xóa, hãy kiểm tra dự án nào đang dùng phông chữ đó.

`fonts/` · `.ttf` · `.otf` · `.ttc`

## 18. Cấu hình phông chữ

Chỉ định phông thay thế mặc định cho dự án hiện tại. Với từng phông, bạn cũng có thể giữ nguyên hoặc chỉ định phông khác. Sau khi sửa, hãy xuất lại rồi kiểm tra trong trò chơi xem có thiếu ký tự hay lỗi nối chữ, ngắt dòng hoặc bố cục từ phải sang trái không.

Trước tiên, hãy kiểm tra tên nhân vật, thuật ngữ và văn phong, rồi dịch giao diện và lời thoại theo từng đợt. Kiểm tra phông chữ, biến và thẻ trước khi xuất. Giải nén trò chơi đã xuất rồi chạy thử để kiểm tra menu, bản lưu và các nhánh cốt truyện.

## 19. Thống kê mức sử dụng

Lọc theo thời gian, dự án, nhà cung cấp và mô hình. Nhấp vào yêu cầu để xem chi tiết. Đặt giá theo mỗi triệu Token. Bỏ trống nghĩa là chưa biết giá, còn 0 nghĩa là miễn phí. Có thể đặt giá theo khung giờ. Việc tính lại chi phí trước đây cần xác nhận riêng.

### Nhật ký yêu cầu

Chi tiết của khoảng 500 yêu cầu gần nhất có thể chứa văn bản gốc và bản dịch. Xóa chi tiết sẽ xóa yêu cầu và phản hồi của mọi dự án, đồng thời giữ lại số liệu sử dụng tổng hợp.

`data/app.db`

> Sau khi nâng cấp từ v0.5.16, bạn vẫn xem được chi tiết các yêu cầu cũ đã lưu nhưng chúng không được tính vào tổng mức sử dụng. Hãy đối chiếu chi phí trước đây với hóa đơn của nhà cung cấp.

## 20. Tùy chọn

Ngôn ngữ ứng dụng mặc định theo hệ thống và cũng ảnh hưởng đến lời nhắc và các phân tích mới tạo. Đổi ngôn ngữ giao diện không làm thay đổi bản dịch hiện có. Tùy chọn được lưu tự động. Nếu lưu thất bại, bạn có thể thử lại. Di chuyển thư mục dữ liệu cần xác nhận riêng.

Khi tạo dự án, hãy chọn một trong 41 ngôn ngữ đích. Mặc định, ngôn ngữ đích theo ngôn ngữ giao diện, nhưng bạn có thể chỉ định trong phần tùy chọn. Để dịch sang ngôn ngữ khác, hãy tạo dự án riêng từ trò chơi gốc.

## 21. Ngôn ngữ dự án

Có thể tự động nhận diện hoặc chỉ định thủ công ngôn ngữ nguồn. Sửa ngôn ngữ cho từng dòng được ưu tiên hơn thiết lập cấp tệp hoặc cảnh. Lớp bản dịch nhận dữ liệu phân biệt chữ hoa và chữ thường. Khi di chuyển, ứng dụng chỉ điền chỗ trống và giữ các liên kết thủ công. Sau khi lưu trữ lớp bản dịch không hoạt động, bạn có thể xem trước việc khôi phục theo từng lô.

Khi mở dự án cũ lần đầu, hãy kiểm tra ngôn ngữ đích và lớp ghi dữ liệu. Việc xác nhận ngôn ngữ không chuyển đổi bản dịch. Hãy xem trước các mục bị ảnh hưởng rồi mới quyết định chuyển dữ liệu, lưu trữ hay khôi phục.

`game/tl/chinese/` · `game/tl/tchinese/`

## 22. Tổng quan dự án

Xem tiến độ dịch và đề xuất cho bước tiếp theo. Từ phần kiểm tra trước khi dịch, mở mục liên kết tên hoặc rà soát văn bản nhúng. Bạn có thể mở lại hướng dẫn làm quen bất cứ lúc nào từ menu trợ giúp.

Trước tiên, hãy kiểm tra tên nhân vật, thuật ngữ và văn phong, rồi dịch giao diện và lời thoại theo từng đợt. Kiểm tra phông chữ, biến và thẻ trước khi xuất. Giải nén trò chơi đã xuất rồi chạy thử để kiểm tra menu, bản lưu và các nhánh cốt truyện.

### Trung tâm tác vụ

Làm mới trang để xem lại các tác vụ. Khi cần xác nhận, hãy mở tác vụ tương ứng và kiểm tra vấn đề trước khi tiếp tục.

Sau khi đóng trình duyệt, các tác vụ vẫn tiếp tục miễn là dịch vụ chạy nền còn hoạt động. Mở lại giao diện để xem tiến độ. Dừng dịch vụ sẽ làm gián đoạn các tác vụ.

Sau khi xảy ra lỗi hoặc gián đoạn, trước tiên hãy kiểm tra tác vụ ban đầu trong trung tâm tác vụ. Nếu có thể thử lại, chỉ xử lý những mục chưa hoàn tất trong phạm vi ban đầu. Nếu không xác nhận được phạm vi, hãy quay lại trang ban đầu và chọn lại. Các yêu cầu đã gửi vẫn có thể bị tính phí.
