# Tìm hiểu DAY01 18.12

## 1. Top down approach dùng mindmap - XMind tool

- Top down approach là phương pháp giải quyết một vấn đề bằng cách bắt đầu từ tổng thể, sau đó chia nhỏ thành các phần, rồi tiếp tục phân tích từng thành phần cho đến khi đạt được mức chi tiết cần thiết
- Mindmap (sơ đồ tư duy) là phương pháp biểu diễn và tổ chức thông tin dưới dạng sơ đồ phân nhánh, trong đó một chủ đề chính nằm ở nhánh trung tâm, các ý tưởng hoặc thành phần liên quan được phát triển thành những nhánh nhỏ xung quanh
- Top down approach dùng mindmap: là phương pháp phân tích và giải quyết vấn đề theo hướng từ tổng thể đến chi tiết, đồng thời sử dụng mindmap để biểu diễn quá trình phân rã vấn đề đó, ví dụ với đề tài AI Agent điều phối quy trình Fine-tune & Data Labeling.

  *(Hình minh họa: mindmap "Production Challenges" với các nhánh Scalability and Cost, Security, Reliability, Observability, Safety and Alignment — xem file PDF gốc.)*

- XMind là một phần mềm dùng để xây dựng sơ đồ tư duy Mindmap, giúp tổ chức, phân rã và biểu diễn các ý tưởng hoặc một hệ thống phức tạp thành những thành phần nhỏ hơn theo cấu trúc phân cấp. Về cơ bản XMind họat động dựa trên việc tạo ra các topic và liên kết chúng thành các nhánh.

Về hướng phát triển của VSF khối phần mềm dùng chung, Top down approach dùng mindmap trong việc phát triển các phần mềm dùng chung cho nội bộ công ty có tích hợp AL/LLM/AI Agent, đào sâu hơn qua việc đọc bài báo **Investigating the User Experience of Mind Map Software: A Comparative Study based on Eye Tracking.**

- Bài báo so sánh khả năng sử dụng của hai phần mềm mindmap là XMind và MindMaster trên 20 người tham gia, theo ba tiêu chí: hiệu quả (tỷ lệ hoàn thành, lỗi, xin trợ giúp), hiệu suất (thời gian và eye tracking) và mức hài lòng (thang SUS, giao diện, cảm xúc).
- Mindmap đặt khái niệm cốt lõi ở trung tâm, các khái niệm liên quan tỏa ra thành nhánh, tạo cấu trúc cây từ tổng quát đến chi tiết, và được dùng trong giáo dục lẫn nhiều lĩnh vực chuyên môn. Theo Beel và Langer, người dùng thường vẽ mindmap nhỏ, ít dùng chú thích hay liên kết và sửa lặp lại trong một đến hai ngày, nên tốc độ thao tác quan trọng hơn lượng thông tin. Bài lấy ba tiêu chí khả dụng của ISO 9241 (hiệu quả, hiệu suất, hài lòng) làm khung đánh giá.
- Phương pháp nghiên cứu:
  
  ❖ Thiết kế nghiên cứu: Kết hợp kiểm thử đánh giá và kiểm thử so sánh; mọi người tham gia vẽ cùng một mindmap kiểu báo cáo công việc theo hình mẫu để kiểm soát biến số, đồng thời thu thập dữ liệu định tính và định lượng  
  ❖ Phần mềm mẫu: Khảo sát 94 phiếu cho thấy XMind được 38 người chọn. Hai phần mềm được chọn theo thị phần nhiều nhất là MindMaster đưa nhiều chức năng ra thanh công cụ và có cloud, chia sẻ online còn XMind đưa chức năng vào menu phụ, tối giản xám-trắng và ẩn bảng định danh mặc định. 2 model được đưa ra so sánh là XMind 11.2.2 và MindMaster 9.0.9, lưu ý XMind được thử là bản 2022  
  ❖ Tác vụ và quy trình: 10 tác vụ gồm tạo mới; nhập chủ đề trung tâm và chủ đề chính; thêm chủ đề phụ; chủ đề tự do và quan hệ; chỉnh style; thêm marker; chèn clipart; đổi màu nền; chỉnh chữ; lưu và xuất PNG  
- Các chỉ số đánh giá:
  
  ❖ Hiệu quả: MindMater hoàn thành tác vụ tốt hơn, ít lỗi hơn  
  ❖ Hiệu suất: Tổng thời gian cho XMind nhiều hơn, bằng khoảng 1.3 lần so với thời gian cho MindMaster do XMind chậm hơn ở phần nhập chủ đề trung tâm và chủ đề chính, chỉnh style nhưng nhanh hơn ở xuất file  
  ❖ Về độ hài lòng: Điểm tổng cho XMind cao hơn, người dùng đánh giá XMind đơn giản và nhất quán nhưng chức năng cất sâu.  
- Như vậy, đánh giá cho XMind là như sau:
  
  ❖ Mức phổ biến: thuận lợi vì nhiều người đã quen với tool này  
  ❖ Thao tác top down: phù hợp phân rã từ gốc đến chi tiết  
  ❖ Lưu, xuất file: Thuận lợi cho việc lưu xuất  
  ❖ Chi phí: thấp, nên thử bản miễn phí trước khi mua license  
  ❖ Chất lượng và khả năng tích hợp AI: Phù hợp định hướng phần mềm nội bộ của VSF  

Như vậy, XMind dùng khi cần dựng cây top-down: bắt đầu từ một mục tiêu lớn rồi chia dần thành module, chức năng, tác vụ, với bản đồ cỡ nhỏ đến vừa (vài chục đến vài trăm nhánh) và sửa lặp lại nhiều lần trong thời gian ngắn. Mindmap chỉ là bước khung ý tưởng, sau đó xuất sang Word, Excel, PDF hoặc Markdown để viết tiếp. (Dùng Mind Master khi dùng với dự án cần cloud và chia sẻ online, nhiều loại sơ đồ hoặc trình chiếu trong cùng một công cụ, hoặc người dùng ít kinh nghiệm không muốn mất công học)

## 2. Nghiên cứu 1 sản phẩm

Nghiên cứu sản phẩm là quá trình thu thập, phân tích và đánh giá thông tin, tìm hiểu người dùng, thị trường, đối thủ và tính khả thi của một sản phẩm nhằm phát triển hoặc cải tiến các mặt hàng đáp ứng nhu cầu khách hàng và xu hướng thị trường. Quá trình này giúp doanh nghiệp hiểu rõ đặc điểm, tính năng, giá trị và các yếu tố ảnh hưởng đến sự thành công của sản phẩm trên thị trường, từ đó triển khai các chiến lược hiệu quả. Ở đây, em trình bày quá trình nghiên cứu và phát triển một sản phẩm mới.

Nghiên cứu bài báo ***Predevelopment Activities Determine New product Success*** chứng minh : thành bại của sản phẩm phần lớn được quyết định trước khi phát triển, đặc biệt ở bước nghiên cứu, không phải ở khâu ra mắt.

- Bước 1: Làm rõ mục tiêu, phạm vi và tiêu chí để đánh giá sản phẩm có đạt hay không (cổng sàng lọc ban đầu): Xác định mục đích (làm mới, cải tiến hay đánh giá để nhập bán), ngân sách, deadline và viết tiêu chí đạt thành con số cụ thể (biên lợi nhuận, thông số kỹ thuật, giải quyết paint point của khách hàng như thế nào) kèm tỷ lệ lợi ích/chi phí. Bước này nhằm loại bỏ các tính năng không phù hợp, sắp xếp ưu tiên đánh đổi giữa phạm vi, thời gian và chi phí (ví dụ không quá 10k$, 15 ngày công và báo cáo sau 1 tháng)
- Bước 2: Nghiên cứu thị trường và nhu cầu khách hàng: Cần biết quy mô, tăng trưởng, phân khúc, cạnh tranh, mức chấp nhận và cách tiếp thị bằng cách gặp các khách hàng chủ chốt, hỏi các chuyên gia về sales và phân phối, đọc các báo cáo ngành. Để ước lượng quy mô thị trường, dùng Top down để đưa về sơ đồ TAM->SAM->SOM, cụ thể như sau:
  
  ❖ TAM: Trả lời câu hỏi nếu mọi người cẩn sản phẩm loại này đều mua thì thị trường bao nhiêu tiền, tức là tìm số liệu quy mô toàn ngành (báo cáo, thống kê, hiệp hội, các hãng nghiên cứu)  
  ❖ SAM: Trả lời câu hỏi trong đó, phần nào nằm trong khu vực, phân khúc giá, kênh bán mà mình phục vụ được, tức là lọc theo khu vực, phân khúc, tầm giá, kênh bán để ra SAM  
  ❖ SOM: Trả lời câu hỏi thực tế trong 1-3 năm đầu mình chiếm được bao nhiêu, tức tìm hiểu thị phần thực tế có thể đạt để tính ra SOM, phục thuộc vào vốn, kênh bán, sức cạnh tranh  

  Nghiên cứu khách hàng đang dùng gì và vì sao, mức hài lòng, thứ tự ưa thích, tiêu chí chọn, và "sản phẩm lý tưởng" của họ. Thực hiện bằng phỏng vấn trực tiếp, khảo sát mẫu lớn, tiếp xúc người dùng chủ chốt và quan sát họ dùng sản phẩm.

  Sau khi dựng xong top-down thì kiểm chứng lại bằng bottom-up dựa trên số liệu thực của doanh nghiệp, ví dụ cụ thể như sau:

  ❖ Top-down: Thị trường danh mục này trên cả nước là 10000 tỷ đồng/năm (TAM) -> Chỉ bán online, trên hai thành phố lớn, tầm giá trung bình 15% thì SAM=1500 tỷ -> Năm đầu đạt 0.1% SAM thì SOM = 1.5 tỷ đồng. Các giả định tính SAM cho bên dưới  

    **Tách 15% thành các bộ lọc (số giả định, để minh họa)**

    | Bộ lọc | Ý nghĩa | Tỷ lệ giả định |
    |---|---|---|
    | Kênh online | Trong doanh thu danh mục này cả nước, bao nhiêu % bán qua online | 50% |
    | Hai thành phố lớn | Trong phần online đó, bao nhiêu % phát sinh ở Hà Nội và TP.HCM | 60% |
    | Tầm giá trung bình | Trong phần đó, bao nhiêu % thuộc tầm giá mình bán | 50% |

    Tính lần lượt:
    - 10.000 tỷ × 50% = **5.000 tỷ** (phần online)
    - 5.000 tỷ × 60% = **3.000 tỷ** (online, hai thành phố)
    - 3.000 tỷ × 50% = **1.500 tỷ** (online, hai thành phố, tầm giá trung) → đây là SAM

  - Bottom-up: 20000 lượt truy cập/tháng, 2% tỷ lệ chuyển đổi thành đơn thì được 400 đơn/tháng -> Giá bán 250.000đ/đơn thì 1 năm thu về 1.2 tỷ đồng, chênh lệch này với top-down thì cần thu hẹp độ bất định của đầu vào (thông số về các lượt truy cập, tỷ lệ chuyển đổi, giá bán)
- Bước 3: Phân tích đối thủ và sản phẩm thay thế: Lập danh sách đối thủ trực tiếp, sản phẩm thay thế và cả lựa chọn "không dùng gì". So sánh tính năng, giá, kênh phân phối, chiến lượt marketing, điểm mạnh và yếu. Quan trọng hơn là cách khách hàng đánh giá từng đối thủ theo từng tiêu chí chọn mua, cùng điểm tốt/xấu và feedback cụ thể của khách hàng.
- Bước 4: Đánh giá tính khả thi kỹ thuật và chuỗi cung ứng: sản phẩm có phát triển được không, cần thêm những giải pháp gì, chi phí là bao nhiêu, có sản xuất được không, vốn và chi phí sản xuất ra sao. Cần xác định các công nghệ cần thiết trước khi đầu tư, yêu cầu kỹ thuật phải rõ để giảm độ bất định, hợp tác sớm với nhà cung cấp và bộ phận sản xuất.
- Bước 5: Tính toán tài chính và mô hình kinh doanh: tách giá vốn (giá mua, vận chuyển, thuế), chi phí vận hành và marketing, tính điểm hòa vốn (số lượng hòa vốn = chi phí cố định / (giá bán − biến phí mỗi đơn vị)), NPV khi đã qua cổng đầu, phân tích độ nhạy theo nhu cầu, giá và chi phí đơn vị, và dựng ba kịch bản (xấu, cơ sở, tốt). Kết quả phải đối chiếu với tiêu chí đạt đặt ở bước 1. Đầu ra là mô hình tài chính, điểm hòa vốn và các kịch bản doanh thu. (NPV (Net Present Value, giá trị hiện tại ròng) là tổng giá trị hiện tại của toàn bộ dòng tiền liên quan đến một sản phẩm hay dự án, trừ đi vốn đầu tư ban đầu. Nó trả lời câu hỏi: sau khi tính cả việc tiền hôm nay có giá trị hơn tiền tương lai, dự án này lời hay lỗ?)
- Bước 6: Thử nghiệm nhỏ và kiểm chứng: Bước sửa thiết kế với chi phí thấp trước khi đưa vào sản xuất thương mại, trình bày concept cho khách hàng mục tiêu bằng mô tả, bản phác, mô hình hoặc slide, rồi đo mức quan tâm, mức thích, ưu tiên, ý định mua và lý do, kèm góp ý sửa thiết kế và lý do từ chối nếu có. Mục đích là xem dự án có đi đúng hướng không, vì chuyển từ nhu cầu sang thiết kế kỹ thuật thường bị lệch. Đầu ra là kết quả kiểm chứng so với ngưỡng đã đặt.
- Bước 7: Tổng hợp báo cáo và đề xuất quyết định: đầu ra phải là một định nghĩa sản phẩm vững chắc: rõ ràng, ổn định, không mơ hồ và đã qua phân tích kinh doanh lẫn khả thi, được hội đồng liên chức năng với tiêu chí công khai thông qua.

## 3. Clean code & Code quality

### 3.1 Clean code

Clean code là khái niệm chỉ chương trình code dễ đọc, dễ hiểu và dễ sửa. Người khác hoặc bản thân nhìn vào là hiểu ngay nó làm gì mà không cần đoán. Sử dụng bài báo ***"To Clean-Code or Not To Clean-Code" A Survey among Practitioners*** để hiểu sâu hơn

Phần mềm ngày nay do nhiều người ở nhiều nơi cùng phát triển, nên code phải dễ hiểu với người khác. Sách *Clean Code* của Robert C. Martin (2009) được nhiều người coi là đồng nghĩa với chất lượng code. Tuy vậy, bằng chứng về việc lập trình viên thực sự nhìn nhận và áp dụng nó ra sao còn ít. Bài đặt ra ba câu hỏi nghiên cứu:

- RQ1: Lập trình viên có đồng ý với các nguyên tắc Clean Code không?
- RQ2: Họ có tin clean code giúp đọc, hiểu, sửa và tái sử dụng code dễ hơn không?
- RQ3: Họ giữ code "sạch" bằng cách nào

Các nguyên tắc để có thể viết Clean code:

- Nguyên tắc chung: KISS (Keep it simple: Luôn chọn giải pháp đơn giản nhất đáp ứng được yêu cầu, tránh thiết kế phức tạp ví dụ dùng vòng lặp for thay vì chuỗi biểu thức lồng nhau), Boy Scout Rule (Mỗi lần sửa một file, hãy dọn thêm một chút như đổi tên biến khó hiểu, tách hàm dài, xóa code chết), Open-Closed Principle (thêm tính năng mới bằng cách thêm code mới, không phải sửa code cũ đang chạy tốt), Minimize Nesting (hạn chế để if/else/while lồng sâu), tách việc xây dựng hệ thống khỏi việc sử dụng
- Đặt tên: Tên có ý nghĩa, thể hiện ý định, đọc được thành tiếng, dễ tìm kiếm; tránh gây hiểu sai và tránh phải "dịch nghĩa" trong đầu
- Hàm: Hàm nhỏ, chỉ làm một việc, không có tác dụng phụ, ít tham số, DRY, tách lệnh và truy vấn
- Comment: Code tự giải thích, comment chỉ để làm rõ ý định hoặc cảnh báo hậu quả
- Định dạng: thụt lề nhất quán, sắp xếp thứ tự và khoảng cách hợp lý
- Xử lý lỗi: Dùng exception thay vì mã lỗi, không truyền và không trả về null
- Lớp: High cohesion, low coupling (tính gắn kết cao, tính liên kết thấp), SRP, lớp nhỏ, đóng gói, một mức trừu tượng cho mỗi hàm

Các bước thực hiện

- Làm rõ yêu cầu trước. Người tham gia đồng ý rằng cần yêu cầu rõ ràng mới viết sạch được.
- Cố gắng viết sạch ngay từ đầu dự án. Giai đoạn đầu dễ viết sạch hơn giai đoạn cuối.
- Viết cho chạy được trước, rồi dọn dẹp sau. Lập trình viên thường viết tạm rồi refactor, vì viết sạch ngay từ đầu khó hơn.
- Refactor (tái cấu trúc) để làm sạch code và giảm nợ kỹ thuật. Tất cả người tham gia đồng ý refactor cải thiện chất lượng code, và bài coi đây là kỹ thuật phổ biến nhất để giữ code sạch.
- Dùng test làm "lưới an toàn". Test đầy đủ giúp tránh việc refactor làm hỏng chức năng.

Các khó khăn khi viết clean code:

- Khó viết sạch ngay từ đầu. Người tham gia đồng ý viết sạch ban đầu khó hơn viết tạm rồi sửa, nên phải trả giá bằng việc refactor về sau.
- Yêu cầu không rõ ràng khiến khó viết sạch.
- Refactor có rủi ro. Một số lập trình viên nêu nguy cơ "làm hỏng chức năng". Refactor cũng có thể tạo thêm nợ kỹ thuật hoặc làm giảm khả năng hiểu code trong ngắn hạn, và thiếu test thì rủi ro này càng cao.
- Áp lực thời gian và deadline. Ý kiến chia đều, không có kết luận có ý nghĩa thống kê. Điều này khác với nghiên cứu trước vốn coi áp lực thời gian là lý do chính khiến người ta không viết code sạch.

### 3.2 Code Quality

Code quality (chất lượng code) là mức độ code đáp ứng tốt cả yêu cầu chức năng lẫn các yêu cầu phi chức năng. Code không chỉ chạy đúng mà còn dễ đọc, dễ sửa, dễ kiểm thử, an toàn và hiệu quả.

Clean code là một phần của code quality. Clean code tập trung vào khả năng đọc và hiểu code, còn code quality bao quát hơn: code còn phải đúng, hiệu quả, an toàn và dễ kiểm thử. Bài báo bạn đọc cũng dùng cách nhìn này, khi nói rằng nhiều người coi Clean Code là "đồng nghĩa" với chất lượng code. Điều đó cho thấy hai khái niệm gắn chặt với nhau chứ không hoàn toàn trùng nhau.

**1. Tiêu chí theo thuộc tính chất lượng (ISO/IEC 25010)**

| Tiêu chí | Câu hỏi đánh giá |
|---|---|
| Đúng chức năng (functional suitability) | Code có làm đúng yêu cầu, xử lý đủ trường hợp biên không? |
| Độ tin cậy (reliability) | Có chạy ổn định, chịu lỗi, phục hồi được khi có sự cố không? |
| Hiệu năng (performance efficiency) | Thời gian xử lý, CPU, RAM, flash có hợp lý không? |
| Bảo mật (security) | Có lỗ hổng như tràn bộ đệm, không kiểm tra đầu vào không? |
| Khả năng bảo trì (maintainability) | Có dễ đọc, dễ sửa, dễ kiểm thử, tách mô-đun tốt, tái sử dụng được không? |

**2. Chỉ số định lượng thường dùng**

| Chỉ số | Ý nghĩa | Ngưỡng tham khảo* |
|---|---|---|
| Cyclomatic complexity | Số đường đi độc lập trong hàm | ≤ 10 mỗi hàm |
| Độ dài hàm / file (SLOC) | Hàm hoặc file quá dài thì khó hiểu | Hàm vài chục dòng |
| Độ sâu lồng nhau (nesting) | Số tầng `if` / `for` lồng nhau | ≤ 3 |
| Mức trùng lặp (duplication) | Tỷ lệ code lặp (vi phạm DRY) | Càng thấp càng tốt (thường < 3–5%) |
| Độ phủ test (coverage) | Tỷ lệ code được test chạm tới | Thường ≥ 70–80% |
| Coupling / cohesion | Mức phụ thuộc giữa module và độ gắn kết trong module | Coupling thấp, cohesion cao |
| Mật độ lỗi (defect density) | Số lỗi trên mỗi 1000 dòng code | Càng thấp càng tốt |
| Code smell / nợ kỹ thuật | Số vấn đề thiết kế hoặc thời gian ước tính để sửa | Theo dõi xu hướng giảm |
| Chỉ số bảo trì (Maintainability Index) | Điểm tổng hợp từ độ phức tạp, độ dài, volume | Điểm cao là tốt |

## 4. 10 Design patterns và SOLID principle

### 4.1 Design patterns

**Design patterns** là các cách giải quyết tổng quát cho những vấn đề lặp đi lặp lại khi thiết kế phần mềm. Chúng không phải code làm sẵn. Chúng là "công thức" mô tả cách tổ chức class và đối tượng để code dễ mở rộng, dễ bảo trì và dễ tái sử dụng. Sau đây là 10 Design Pattern

#### Singleton

Chỉ một thể hiện duy nhất: Dùng cho cấu hình, logger, kết nối DB, ví dụ nạp model AI nặng

Trước khi dùng Singleton:

```python
class Model:
    def __init__(self):
        print("Nạp model vào GPU...")   # tốn vài giây + nhiều VRAM

a = Model()   # nạp lần 1
b = Model()   # nạp lần 2 (lãng phí)
print(a is b) # False
```

Kết quả: in "Nạp model..." 2 lần, tốn gấp đôi bộ nhớ, `a` và `b` là hai đối tượng khác nhau.

Sau khi dùng Singleton:

```python
class Model:
    _instance = None
    def __new__(cls):
        if cls._instance is None:
            print("Nạp model vào GPU...")
            cls._instance = super().__new__(cls)
        return cls._instance

a = Model()   # nạp lần 1
b = Model()   # dùng lại, không nạp nữa
print(a is b) # True
```

Kết quả: chỉ in "Nạp model..." 1 lần, `a` và `b` là cùng một đối tượng.

Điểm khác biệt nằm ở `__new__`: nó kiểm tra đã có đối tượng chưa. Nếu có thì trả lại bản cũ, nếu chưa thì mới tạo.

#### Factory Method

Tạo đối tượng mà không lộ class cụ thể: Dùng khi chọn loại đối tượng theo tham số, ví dụ tạo model theo tên lấy từ file cấu hình

Trước khi dùng Factory:

```python
class LLM:        pass
class Embedding:  pass

loai = "llm"                       # đọc từ config
if loai == "llm":
    model = LLM()
elif loai == "embedding":
    model = Embedding()
```

Mỗi nơi cần tạo model đều phải lặp lại chuỗi `if/elif` này. Thêm loại model mới (ví dụ `Classifier`) là phải đi sửa **tất cả** các nơi đó.

Sau khi dùng Factory:

```python
class LLM:        pass
class Embedding:  pass

def tao_model(loai):
    cac_loai = {"llm": LLM, "embedding": Embedding}
    return cac_loai[loai]()

model = tao_model("llm")
```

Nơi dùng chỉ cần gọi `tao_model("llm")`. Thêm loại mới chỉ sửa **một chỗ** là dict `cac_loai`.

#### Builder

Dựng đối tượng phức tạp từng bước, dùng khi có nhiều tham số tùy chọn, ví dụ dựng một prompt gồm nhiều tùy chọn:

Trước khi dùng Builder:

```python
class Prompt:
    def __init__(self, system, few_shot, context, question):
        self.text = f"{system}\n{few_shot}\n{context}\n{question}"

p = Prompt("Trả lời ngắn gọn", "", "HUST thành lập 1956", "HUST thành lập năm nào?")
```

Phải nhớ đúng **thứ tự** tham số. Phần nào không dùng (như `few_shot`) vẫn phải truyền chuỗi rỗng `""`. Càng nhiều tham số càng dễ nhầm và khó đọc.

Sau khi dùng Builder:

```python
class PromptBuilder:
    def __init__(self):
        self.parts = []
    def system(self, s):
        self.parts.append(f"[SYSTEM] {s}"); return self
    def context(self, c):
        self.parts.append(f"[DOC] {c}"); return self
    def question(self, q):
        self.parts.append(f"[Q] {q}"); return self
    def build(self):
        return "\n".join(self.parts)

p = PromptBuilder().system("Trả lời ngắn gọn").context("HUST thành lập 1956").question("HUST thành lập năm nào?").build()
```

Mỗi phần được gọi **theo tên**, phần nào không cần thì bỏ qua, không phải truyền giá trị rỗng.

*p = PromptBuilder().system("Trả lời ngắn gọn").context("HUST thành lập 1956").question("HUST thành lập năm nào?").build()*

#### Adapter

Chuyển giao diện này sang giao diện khác: Dùng khi tích hợp thư viện cũ hoặc bên thứ 3 có giao diện không khớp, ví dụ hai nhà cung cấp LLM có hai các gọi khác nhau:

Trước khi dùng Adapter:

```python
class ClientA:
    def chat(self, msgs): return f"A: {msgs[-1]}"

class ClientB:
    def complete(self, text): return f"B: {text}"

def hoi(client, loai, prompt):
    if loai == "A":
        return client.chat([prompt])
    elif loai == "B":
        return client.complete(prompt)
```

Code gọi phải biết **từng client có giao diện gì**. Thêm nhà cung cấp mới là phải sửa hàm `hoi`.

Sau khi dùng Adapter:

```python
class ClientA:
    def chat(self, msgs): return f"A: {msgs[-1]}"

class ClientB:
    def complete(self, text): return f"B: {text}"

class AdapterA:
    def __init__(self, client): self.client = client
    def generate(self, prompt): return self.client.chat([prompt])

class AdapterB:
    def __init__(self, client): self.client = client
    def generate(self, prompt): return self.client.complete(prompt)

for llm in (AdapterA(ClientA()), AdapterB(ClientB())):
    print(llm.generate("Xin chào"))    # gọi giống hệt nhau
```

Code gọi chỉ biết một cách duy nhất: `generate(prompt)`. Thêm nhà cung cấp mới chỉ cần viết thêm một adapter, không sửa code đang chạy.

#### Decorator

Thêm chức năng mà không sửa class gốc, ví dụ đo thời gian gọi model mà không cần sửa class gốc

Trước khi dùng Decorator:

```python
import time

def goi_model(prompt):
    t0 = time.time()                            # code đo thời gian lẫn vào hàm
    kq = f"Trả lời: {prompt}"
    print(f"Mất {time.time() - t0:.3f}s")       # lặp lại ở mọi hàm cần đo
    return kq

def embed(text):
    t0 = time.time()
    kq = [0.1, 0.2]
    print(f"Mất {time.time() - t0:.3f}s")
    return kq
```

Code đo thời gian bị **lặp** ở từng hàm và trộn lẫn với logic chính. Muốn đổi cách đo là phải sửa từng hàm.

Sau khi dùng Decorator:

```python
import time

def do_thoi_gian(f):
    def wrapper(*args, **kwargs):
        t0 = time.time()
        kq = f(*args, **kwargs)
        print(f"Mất {time.time() - t0:.3f}s")
        return kq
    return wrapper

@do_thoi_gian
def goi_model(prompt):
    return f"Trả lời: {prompt}"

@do_thoi_gian
def embed(text):
    return [0.1, 0.2]

goi_model("Xin chào")
```

Hàm gốc chỉ còn logic chính. Chỗ nào cần đo thì thêm một dòng `@do_thoi_gian`.

#### Façade

Một cửa vào đơn giản cho hệ thống phức tạp, ví dụ hệ thống RAG có nhiều bước bên trong

Trước khi dùng Facade:

```python
class Embedder:
    def encode(self, text): return set(text.split())

class Store:
    def search(self, vec): return ["STM32 là vi điều khiển ARM"]

class Generator:
    def generate(self, prompt): return f"Trả lời dựa trên: {prompt}"

# Nơi nào cần hỏi đáp cũng phải làm đủ 4 bước:
vec  = Embedder().encode("STM32 là gì")
docs = Store().search(vec)
prompt = f"Tài liệu: {docs}\nCâu hỏi: STM32 là gì"
print(Generator().generate(prompt))
```

Người dùng phải **biết hết các bước** (embed, tìm kiếm, ghép prompt, sinh câu trả lời) và gọi đúng thứ tự. Mỗi nơi dùng lại lặp đoạn này, đổi quy trình là phải sửa khắp nơi.

Sau khi dùng Facade:

```python
class RAG:
    def __init__(self):
        self.embedder = Embedder()
        self.store = Store()
        self.gen = Generator()

    def ask(self, cau_hoi):
        vec = self.embedder.encode(cau_hoi)
        docs = self.store.search(vec)
        prompt = f"Tài liệu: {docs}\nCâu hỏi: {cau_hoi}"
        return self.gen.generate(prompt)

print(RAG().ask("STM32 là gì"))
```

Người dùng chỉ gọi **một hàm** `ask()`. Muốn đổi quy trình bên trong (thêm rerank, đổi vector store) thì chỉ sửa trong `RAG`, code bên ngoài không đổi.

#### Strategy

Đổi thuật toán lúc chạy, ví dụ với việc chia nhỏ văn bản (chunking) trước khi đưa vào model, với nhiều cách chia khác nhau.

Trước khi dùng Strategy:

```python
def chia_nho(text, cach):
    if cach == "cau":
        return [c.strip() + "." for c in text.split(".") if c.strip()]
    elif cach == "tu":
        w = text.split()
        return [" ".join(w[i:i+4]) for i in range(0, len(w), 4)]
    elif cach == "ky_tu":
        return [text[i:i+20] for i in range(0, len(text), 20)]
```

Mọi cách chia nằm trong **một hàm** với chuỗi `if/elif`. Thêm cách mới là phải sửa hàm này, hàm càng dài càng khó đọc và dễ làm hỏng cách cũ.

Sau khi dùng Strategy:

```python
def theo_cau(text):
    return [c.strip() + "." for c in text.split(".") if c.strip()]

def theo_tu(text):
    w = text.split()
    return [" ".join(w[i:i+4]) for i in range(0, len(w), 4)]

def xu_ly(text, chien_luoc):
    return chien_luoc(text)

van_ban = "Học máy thú vị. Học sâu cần nhiều dữ liệu."
print(xu_ly(van_ban, theo_cau))
print(xu_ly(van_ban, theo_tu))
```

Mỗi cách chia là một hàm riêng. Thêm cách mới chỉ cần viết thêm một hàm, `xu_ly` không đổi.

#### Observer

Thay đổi một nơi, nhiều nơi tự cập nhật, ví dụ vòng lặp huấn luyện model, mỗi epoch chỉ cần ghi log, lưu checkpoint và kiểm tra dừng sớm

Trước khi dùng Observer:

```python
def train(epochs):
    loss = 1.0
    for e in range(1, epochs + 1):
        loss *= 0.6
        print(f"epoch {e} loss {loss:.3f}")          # ghi log
        if loss < 0.3:
            print("lưu checkpoint")                  # lưu model
        if loss < 0.1:
            print("dừng sớm"); break                 # early stopping

train(10)
```

Mọi việc phụ (log, checkpoint, dừng sớm) **nhét thẳng** vào vòng lặp huấn luyện. Muốn thêm việc mới, như gửi thông báo Telegram, là phải sửa hàm `train`, và hàm này ngày càng rối.

Sau khi dùng Observer *(lưu ý: trong PDF gốc, hình "sau khi dùng Observer" bị chép trùng với hình "trước"; đoạn code dưới đây được viết lại theo đúng ý của mẫu Observer)*:

```python
class Logger:
    def cap_nhat(self, e, loss):
        print(f"epoch {e} loss {loss:.3f}")

class Checkpoint:
    def cap_nhat(self, e, loss):
        if loss < 0.3:
            print("lưu checkpoint")

class EarlyStop:
    def __init__(self):
        self.dung = False
    def cap_nhat(self, e, loss):
        if loss < 0.1:
            print("dừng sớm")
            self.dung = True

def train(epochs, observers, early_stop):
    loss = 1.0
    for e in range(1, epochs + 1):
        loss *= 0.6
        for ob in observers:
            ob.cap_nhat(e, loss)
        if early_stop.dung:
            break

es = EarlyStop()
train(10, [Logger(), Checkpoint(), es], es)
```

Hàm `train` chỉ thông báo cho các observer. Muốn thêm gửi Telegram chỉ cần viết thêm một observer, không sửa `train`.

#### State

Hành vi thay đổi theo trạng thái, ví dụ vòng đời của một model qua các giai đoạn Draft -> Training -> Deployed

Trước khi dùng State:

```python
class ModelJob:
    def __init__(self):
        self.trang_thai = "draft"

    def tiep(self):
        if self.trang_thai == "draft":
            print("Bắt đầu train")
            self.trang_thai = "training"
        elif self.trang_thai == "training":
            print("Train xong, deploy")
            self.trang_thai = "deployed"
        elif self.trang_thai == "deployed":
            print("Đang chạy, không đổi")

job = ModelJob()
job.tiep(); job.tiep(); job.tiep()
```

Trạng thái là một chuỗi, và mọi hành vi nằm trong **một chuỗi `if/elif`**. Thêm trạng thái mới (ví dụ `evaluating`) là phải sửa hàm này, và nếu có thêm phương thức khác (`dung`, `rollback`) thì mỗi phương thức lại có một chuỗi `if/elif` tương tự. Rất dễ sót.

Sau khi dùng State *(lưu ý: trong PDF gốc, hình "sau khi dùng State" cũng bị chép trùng với hình "trước"; đoạn code dưới đây được viết lại theo đúng ý của mẫu State)*:

```python
class Draft:
    def tiep(self, job):
        print("Bắt đầu train")
        job.trang_thai = Training()

class Training:
    def tiep(self, job):
        print("Train xong, deploy")
        job.trang_thai = Deployed()

class Deployed:
    def tiep(self, job):
        print("Đang chạy, không đổi")

class ModelJob:
    def __init__(self):
        self.trang_thai = Draft()

    def tiep(self):
        self.trang_thai.tiep(self)

job = ModelJob()
job.tiep(); job.tiep(); job.tiep()
```

Mỗi trạng thái là một class riêng, tự biết hành vi và trạng thái kế tiếp. Thêm trạng thái mới chỉ cần thêm một class.

#### Command

Đóng gói một yêu cầu thành đối tượng, ví dụ các bước tiền xử lý dữ liệu, cần hoàn tác (undo) được

Trước khi dùng Command:

```python
data = ["Cat", "cat", "DOG"]

data = [s.lower() for s in data]      # viết thường
data = list(dict.fromkeys(data))      # xóa trùng

print(data)    # ['cat', 'dog']
# Muốn quay lại bước trước? Không có cách, dữ liệu gốc đã mất.
```

Mỗi bước là một dòng lệnh chạy ngay, **không lưu lại** đã làm gì. Muốn hoàn tác hay chạy lại cùng chuỗi bước trên dữ liệu khác thì phải tự nhớ và viết lại.

Sau khi dùng Command:

```python
class VietThuong:
    def chay(self, data):
        self.cu = list(data)                 # lưu bản cũ
        return [s.lower() for s in data]
    def hoan_tac(self):
        return self.cu

class XoaTrung:
    def chay(self, data):
        self.cu = list(data)
        return list(dict.fromkeys(data))
    def hoan_tac(self):
        return self.cu

data = ["Cat", "cat", "DOG"]
lich_su = []
for lenh in (VietThuong(), XoaTrung()):
    data = lenh.chay(data)
    lich_su.append(lenh)

print(data)                        # ['cat', 'dog']
data = lich_su.pop().hoan_tac()
print(data)                        # ['cat', 'cat', 'dog']  (đã undo XoaTrung)
```

Mỗi bước là một **đối tượng** biết cách chạy và cách hoàn tác. Có thể lưu, xếp hàng, chạy lại hoặc undo.

### 4.2 SOLID Principle

SOLID là tên viết tắt của 5 nguyên tắc thiết kế hướng đối tượng, do Robert C. Martin (Uncle Bob) phổ biến. Design patterns là các "công thức" cụ thể, còn SOLID là nguyên tắc nền giải thích vì sao các công thức đó tốt.

| Chữ | Nguyên tắc | Ý chính |
|---|---|---|
| S | Single Responsibility (đơn trách nhiệm) | Mỗi class chỉ làm **một việc**, chỉ có một lý do để thay đổi. |
| O | Open/Closed (đóng/mở) | **Mở** để mở rộng, **đóng** để sửa đổi: thêm tính năng bằng code mới, không sửa code cũ. |
| L | Liskov Substitution (thay thế Liskov) | Class con phải thay được class cha mà chương trình vẫn chạy đúng. |
| I | Interface Segregation (tách giao diện) | Nhiều giao diện nhỏ, chuyên biệt tốt hơn một giao diện to ôm đồm. |
| D | Dependency Inversion (đảo ngược phụ thuộc) | Code cấp cao phụ thuộc vào **giao diện trừu tượng**, không phụ thuộc class cụ thể. |

Sau đây là 10 ví dụ về SOLID principle, 5 nguyên tắc, mỗi nguyên tắc 2 ví dụ

#### Hàm xử lý đơn hàng làm quá nhiều việc (Đơn trách nhiệm)

```python
# Sai: tính tiền + lưu DB + gửi email trong một hàm
def xu_ly_don(don):
    tong = sum(m.gia for m in don.mon)
    db.save(don, tong)
    gui_email(don.khach, f"Tổng: {tong}")

# Đúng: mỗi việc một hàm/class
def tinh_tong(don): return sum(m.gia for m in don.mon)
def luu_don(don, tong): db.save(don, tong)
def thong_bao(don, tong): gui_email(don.khach, f"Tổng: {tong}")
```

#### Class User vừa kiểm tra vừa lưu (Đơn trách nhiệm)

```python
# Sai
class User:
    def validate_email(self): ...
    def save_to_db(self): ...

# Đúng
class User: ...                 # chỉ chứa dữ liệu
class UserValidator: ...        # kiểm tra
class UserRepository: ...       # lưu trữ
```

#### Giảm giá theo loại khách (Đóng/Mở)

```python
# Sai: thêm loại khách là sửa hàm
def giam_gia(loai, gia):
    if loai == "vip": return gia * 0.8
    elif loai == "thuong": return gia * 0.95

# Đúng: thêm class mới, không sửa code cũ
class GiamGia:
    def tinh(self, gia): ...
class Vip(GiamGia):
    def tinh(self, gia): return gia * 0.8
class Thuong(GiamGia):
    def tinh(self, gia): return gia * 0.95
```

#### Xuất báo cáo nhiều định dạng (Đóng/mở)

```python
# Đúng: thêm PDF/Excel chỉ cần thêm class
class Exporter:
    def xuat(self, data): ...
class CsvExporter(Exporter):
    def xuat(self, data): return ",".join(data)
class JsonExporter(Exporter):
    def xuat(self, data): return str(data)
```

#### Hình vuông kế thừa hình chữ nhật (ví dụ kinh điển) (Thay thế Liskov)

```python
class ChuNhat:
    def dat_rong(self, w): self.w = w
    def dat_cao(self, h): self.h = h

class Vuong(ChuNhat):          # Sai: đặt rộng thì cao cũng phải đổi
    def dat_rong(self, w): self.w = self.h = w
```

Code đang dùng `ChuNhat` mong chiều rộng và cao độc lập, nên truyền `Vuong` vào sẽ ra kết quả sai. Cách đúng: cho hai class cùng kế thừa một class `Hinh` chung có `dien_tich()`.

#### Class con từ chối làm việc của cha (Thay thế Liskov)

```python
class File:
    def ghi(self, d): ...

class FileChiDoc(File):
    def ghi(self, d): raise Exception("Không được ghi")   # Sai: phá vỡ hợp đồng
```

Cách đúng: tách `FileDoc` (chỉ có `doc`) và `FileGhi` (có thêm `ghi`).

#### Máy in đa năng và máy in thường (Tách giao diện)

*(Lưu ý: trong PDF gốc, hình của mục này bị chép nhầm thành code ví dụ `File`/`FileChiDoc` của mục trước; đoạn code dưới đây viết theo đúng tiêu đề "Máy in đa năng và máy in thường".)*

```python
# Sai: giao diện to ôm đồm, máy in thường buộc phải có cả scan/fax
class MayDaNang:
    def in_(self, d): ...
    def scan(self, d): ...
    def fax(self, d): ...

class MayInThuong(MayDaNang):
    def in_(self, d): ...
    def scan(self, d): raise Exception("Không hỗ trợ")
    def fax(self, d): raise Exception("Không hỗ trợ")

# Đúng: tách thành các giao diện nhỏ
class MayIn:
    def in_(self, d): ...
class MayScan:
    def scan(self, d): ...
class MayFax:
    def fax(self, d): ...

class MayInThuong(MayIn): ...                    # chỉ in
class MayDaNang(MayIn, MayScan, MayFax): ...     # đủ chức năng
```

#### Repository chỉ đọc và đọc ghi (Tách giao diện)

```python
class DocData:
    def lay(self, id): ...
class GhiData:
    def luu(self, d): ...

class BaoCao:                    # chỉ cần đọc nên chỉ nhận DocData
    def __init__(self, nguon: DocData): ...
```

#### Service phụ thuộc thẳng vào MySQL (Đảo ngược phụ thuộc)

```python
# Sai: gắn chặt vào MySQL
class DonService:
    def __init__(self):
        self.db = MySQL()

# Đúng: nhận vào bất kỳ kho dữ liệu nào
class DonService:
    def __init__(self, db):        # MySQL, Postgres hay bản giả để test
        self.db = db
```

#### Gửi thông báo qua email hoặc SMS (Đảo ngược phụ thuộc)

```python
class ThongBao:
    def __init__(self, kenh):      # kenh có hàm gui()
        self.kenh = kenh
    def bao(self, msg): self.kenh.gui(msg)

ThongBao(Email()).bao("Xong")
ThongBao(Sms()).bao("Xong")        # đổi kênh không sửa ThongBao
```

Khi viết test, truyền một `KenhGia` vào là chạy được mà không cần gửi tin thật.

## 5. Autonomy at work

Autonomy at work (quyền tự chủ trong công việc) là mức độ một người được tự quyết định *làm việc như thế nào*: chọn cách làm, sắp xếp thời gian và đưa ra quyết định mà không cần ai giám sát từng bước.

Ba chiều chính (theo mô hình đặc điểm công việc của Hackman & Oldham, và lý thuyết tự quyết của Deci & Ryan):

- Cách làm (method autonomy): tự chọn phương pháp, công cụ.
- Lịch trình (scheduling autonomy): tự sắp xếp khi nào làm, làm theo thứ tự nào.
- Tiêu chí (criteria autonomy): có tiếng nói trong việc đặt chuẩn đánh giá, ưu tiên.

Điểm cần phân biệt:

- Autonomy không phải là làm tùy ý. Mục tiêu và kết quả vẫn do tổ chức đặt ra, người làm chỉ tự quyết *con đường* đi tới đó.
- Autonomy khác với empowerment (trao quyền): empowerment là tổ chức chủ động giao thêm quyền quyết định. Autonomy là trải nghiệm thực tế của người làm về mức độ tự chủ họ có.

Vì sao quan trọng: theo lý thuyết tự quyết (Self-Determination Theory), autonomy là một trong ba nhu cầu tâm lý cơ bản, cùng với năng lực (competence) và sự gắn kết (relatedness). Khi được đáp ứng, nó thường đi cùng động lực nội tại, sự hài lòng và gắn bó cao hơn.

**Ví dụ thực tế**

| Mức autonomy | Ví dụ |
|---|---|
| **Thấp** | Nhân viên call center phải đọc đúng kịch bản, bị giới hạn thời gian mỗi cuộc gọi. Kỹ sư vận hành dây chuyền làm theo SOP cố định, không được đổi bước. |
| **Trung bình** | Kỹ sư firmware được giao tính năng và deadline, tự chọn thiết kế và công cụ, nhưng phải qua code review. |
| **Cao** | Làm việc linh hoạt (chọn giờ, chọn nơi làm), miễn đạt kết quả. Google từng cho kỹ sư dành khoảng 20% thời gian cho dự án tự chọn. Nhóm phát triển Agile tự quyết cách chia việc trong sprint. |
