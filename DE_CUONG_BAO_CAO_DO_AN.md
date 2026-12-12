# BÁO CÁO ĐỒ ÁN TỐT NGHIỆP / ĐỒ ÁN CHUYÊN NGÀNH
## ĐỀ TÀI: NGHIÊN CỨU VÀ XÂY DỰNG HỆ THỐNG TỰ ĐỘNG HÓA DEVSECOPS CODE REVIEW DỰA TRÊN KIẾN TRÚC ĐA TÁC TỬ (MULTI-AGENT AI)

---

**Sinh viên thực hiện:** Trần Thành Đạt  
**Chuyên ngành:** Kỹ thuật Phần mềm / An toàn Thông tin  
**Giảng viên hướng dẫn:** [Tên Giảng Viên Hướng Dẫn]  
**Thời gian hoàn thành:** Năm 2026  

---

# MỤC LỤC TỔNG THỂ CỦA CUỐN BÁO CÁO

- **LỜI CAM ĐOAN**
- **LỜI CẢM ƠN**
- **TÓM TẮT ĐỒ ÁN (TIẾNG VIỆT & TIẾNG ANH - ABSTRACT)**
- **DANH MỤC CÁC TỪ VIẾT TẮT**
- **DANH MỤC HÌNH VẼ VÀ BIỂU ĐỒ**
- **DANH MỤC BẢNG BIỂU**
- **CHƯƠNG 1: GIỚI THIỆU ĐỀ TÀI & TỔNG QUAN** *(Nội dung chi tiết)*
  - 1.1. Bối cảnh và Tính cấp thiết của đề tài
  - 1.2. Thách thức của quy trình Code Review và bảo mật truyền thống
  - 1.3. Mục tiêu và Nhiệm vụ nghiên cứu
  - 1.4. Đối tượng và Phạm vi nghiên cứu
  - 1.5. Các đóng góp chính của đề tài
  - 1.6. Bố cục cuốn báo cáo đồ án
- **CHƯƠNG 2: CƠ SỞ LÝ THUYẾT VÀ CÔNG NGHỆ NỀN TẢNG** *(Nội dung chi tiết)*
  - 2.1. Chu trình DevSecOps và Tự động hóa CI/CD
  - 2.2. Tổng quan về Hệ thống Đa tác tử (Multi-Agent Systems - MAS)
  - 2.3. Mô hình Ngôn ngữ Lớn (LLMs) và Kỹ thuật Prompt Engineering
  - 2.4. Cơ chế Tranh luận & Đạt Đồng thuận (Multi-Agent Debate & Consensus)
  - 2.5. Các chuẩn phân loại an toàn thông tin: OWASP Top 10 và CWE
  - 2.6. Kỹ thuật Thực thi Cô lập trong Sandbox (Sandbox Execution)
  - 2.7. Các công nghệ và thư viện nền tảng sử dụng trong hệ thống
- **CHƯƠNG 3: PHÂN TÍCH VÀ THIẾT KẾ HỆ THỐNG** *(Nội dung chi tiết)*
  - 3.1. Phân tích Yêu cầu Hệ thống
  - 3.2. Thiết kế Kiến trúc Tổng thể Hệ thống
  - 3.3. Thiết kế Cơ sở Dữ liệu Quan hệ
  - 3.4. Thiết kế Chi tiết Kịch bản Tranh luận Chéo 5 Vòng giữa 3 Agent
  - 3.5. Thiết kế Kiến trúc Hàng đợi Bất đồng bộ (Async Queue & Worker Pool)
  - 3.6. Thiết kế Giao diện Quản trị Web Dashboard
- **CHƯƠNG 4: HIỆN THỰC HÓA VÀ CÀI ĐẶT HỆ THỐNG** *(Khung đề cương chi tiết)*
  - 4.1. Môi trường triển khai và cấu trúc mã nguồn
  - 4.2. Cài đặt các Agent (Reviewer, Security Specialist, QA Sandbox)
  - 4.3. Cài đặt Bộ điều phối Tranh luận và Xuất Báo cáo Markdown
  - 4.4. Cài đặt Tích hợp GitHub/GitLab REST API và Webhook
  - 4.5. Cài đặt Hàng đợi Bất đồng bộ và Dashboard Frontend
- **CHƯƠNG 5: THỬ NGHIỆM, ĐÁNH GIÁ VÀ BÀN LUẬN KẾT QUẢ** *(Khung đề cương chi tiết)*
  - 5.1. Thiết kế Bộ Dữ liệu Mẫu Kiểm thử (Ground Truth Benchmark Suite)
  - 5.2. Kịch bản Kiểm thử Tự động Tổng thể (End-to-End Test)
  - 5.3. Đánh giá Độ chính xác: Precision, Recall và F1-Score
  - 5.4. Đánh giá Hiệu năng: Đo lường độ trễ hàng đợi và Thông lượng
  - 5.5. So sánh với các phương pháp tiếp cận đơn tác tử (Single-Agent)
- **CHƯƠNG 6: KẾT LUẬN VÀ HƯỚNG PHÁT TRIỂN** *(Khung đề cương chi tiết)*
  - 6.1. Những kết quả đã đạt được
  - 6.2. Những hạn chế còn tồn tại
  - 6.3. Định hướng phát triển trong tương lai
- **TÀI LIỆU THAM KHẢO**

---

# NỘI DUNG CHI TIẾT CÁC CHƯƠNG ĐẦU

---

## CHƯƠNG 1: GIỚI THIỆU ĐỀ TÀI & TỔNG QUAN

### 1.1. Bối cảnh và Tính cấp thiết của đề tài
Trong kỷ nguyên số hóa và chuyển đổi đám mây (Cloud Native), tốc độ phát hành phần mềm đã trở thành yếu tố quyết định năng lực cạnh tranh của doanh nghiệp. Các phương pháp luận phát triển hiện đại như Agile, DevOps cùng quy trình Tích hợp liên tục / Triển khai liên tục (**CI/CD**) đòi hỏi các nhóm lập trình phải tích hợp mã nguồn mới vào hệ thống hàng chục, thậm chí hàng trăm lần mỗi ngày thông qua các Pull Request (PR) hoặc Merge Request (MR).

Tuy nhiên, áp lực về tiến độ phát hành thường dẫn đến việc các yếu tố về an toàn thông tin và chất lượng mã nguồn bị bỏ ngỏ. Các nghiên cứu gần đây chỉ ra rằng chi phí khắc phục một lỗ hổng bảo mật hoặc lỗi logic khi phần mềm đã vận hành trên môi trường thực tế (Production) cao gấp từ 15 đến 60 lần so với việc phát hiện và xử lý ngay tại giai đoạn phát triển mã nguồn (Development Phase). Do đó, xu hướng chuyển dịch an ninh sang bên trái (**Shift-Left Security**) trong mô hình **DevSecOps** đã trở thành tiêu chuẩn bắt buộc trong ngành công nghiệp phần mềm.

### 1.2. Thách thức của quy trình Code Review và bảo mật truyền thống
Mặc dù nhận thức về an ninh ngày càng tăng, các phương thức kiểm soát mã nguồn hiện nay vẫn bộc lộ nhiều điểm nghẽn nghiêm trọng:
1. **Kiểm tra thủ công (Manual Code Review):**
   - Đòi hỏi các kỹ sư cao cấp (Senior Developers / Security Champions) dành hàng giờ đồng hồ mỗi ngày để đọc từng dòng mã.
   - Dễ bị bỏ sót lỗi do mệt mỏi, thiếu kinh nghiệm chuyên sâu về bảo mật hoặc áp lực thời gian bàn giao.
2. **Công cụ Quét mã tĩnh truyền thống (SAST - Static Application Security Testing):**
   - Dựa chủ yếu trên các tập luật biểu thức chính quy (Regex Rules) hoặc phân tích cú pháp tĩnh (AST).
   - Tỷ lệ cảnh báo giả (**False Positives**) rất cao (thường từ 30% đến trên 50%), gây ra hiện tượng "kiệt sức vì cảnh báo" (Alert Fatigue), khiến lập trình viên mất niềm tin và dần lờ đi các thông báo của công cụ.
   - Hoàn toàn bất lực trước các lỗi logic kinh doanh phức tạp (Business Logic Flaws) như lỗi chia cho 0, vòng lặp vô tận khi xử lý ngoại lệ hay điều kiện biên trong nghiệp vụ.
3. **Mô hình AI Đơn Tác tử (Single-Agent LLM):**
   - Việc chỉ sử dụng một Prompt đơn lẻ cho một mô hình ngôn ngữ lớn (LLM) duy nhất thường dẫn đến hiện tượng "ảo giác" (Hallucination), tự bịa ra các lỗi không có thật hoặc không thể đánh giá đa chiều giữa tính đúng đắn logic và lỗ hổng bảo mật.
4. **Nghẽn cổ chai khi dồn tải (High Concurrent Webhook Traffic):**
   - Khi có nhiều PR gửi về cùng lúc, hệ thống xử lý tuần tự dạng đồng bộ (Synchronous) dễ bị nghẽn (Timeout), làm gián đoạn chuỗi CI/CD của tổ chức.

### 1.3. Mục tiêu và Nhiệm vụ nghiên cứu
- **Mục tiêu tổng quát:** Nghiên cứu, thiết kế và phát triển một hệ thống tự động hóa rà soát mã nguồn DevSecOps thông minh, kết hợp giữa **Hệ thống Đa tác tử (Multi-Agent Systems)**, **Cơ chế tranh luận chéo (Debate & Consensus)** và **Thực thi kiểm thử cô lập (Sandbox Execution)** nhằm đạt độ chính xác cao, triệt tiêu cảnh báo giả và tự động hóa toàn diện quy trình CI/CD.
- **Nhiệm vụ cụ thể:**
  1. Xây dựng 3 AI Agent chuyên biệt: Agent 1 (Reviewer) kiểm tra lỗi logic; Agent 2 (Security) quét lỗ hổng OWASP/CWE; Agent 3 (QA) sinh và thực thi Unit Test trong Sandbox.
  2. Thiết kế giao thức giao tiếp nối tiếp và cơ chế tranh luận chéo 5 vòng giữa 3 Agent nhằm thống nhất kết luận, loại bỏ False Positives và chuẩn hóa mức độ rủi ro (Severity).
  3. Xây dựng dịch vụ kết nối Git REST API tự động POST kết quả phân tích lên Pull Request Comment.
  4. Thiết kế cơ sở dữ liệu lưu trữ lịch sử kiểm toán (Audit Trail) và thuật toán tự động khai phá FAQ lập trình viên.
  5. Thiết kế kiến trúc hàng đợi bất đồng bộ (Async Queue & Worker Pool) giúp hệ thống xử lý mượt mà lưu lượng Webhook tải cao không timeout.
  6. Xây dựng Web Dashboard trực quan và bộ công cụ kiểm thử E2E Benchmark đánh giá độ chính xác Precision/Recall.

### 1.4. Đối tượng và Phạm vi nghiên cứu
- **Đối tượng nghiên cứu:** 
  - Quy trình DevSecOps và tích hợp mã nguồn trong Git.
  - Các kỹ thuật Prompt Engineering nâng cao (Chain-of-Thought, In-Context Learning).
  - Lý thuyết tương tác và cơ chế đồng thuận trong Hệ thống Đa tác tử (Multi-Agent Systems).
  - Các lỗ hổng bảo mật phổ biến thuộc danh mục OWASP Top 10 và mã định danh CWE.
- **Phạm vi áp dụng:**
  - Áp dụng trên mã nguồn phát triển bằng ngôn ngữ Python và Node.js.
  - Tích hợp với hai nền tảng lưu trữ mã nguồn phổ biến nhất thế giới: GitHub và GitLab.
  - Triển khai trên môi trường Backend FastAPI kết hợp cơ sở dữ liệu SQLite/PostgreSQL.

### 1.5. Các đóng góp chính của đề tài
1. **Đề xuất quy trình rà soát đa tác tử khép kín:** Phân định rõ ràng trách nhiệm giữa Logic Review, Security Scanning và QA Testing, giúp mở rộng ngữ cảnh phân tích của mô hình AI mà không bị quá tải token.
2. **Hiện thực hóa cơ chế Tranh luận 5 Vòng (Multi-Agent Debate Protocol):** Cung cấp phương pháp luận giảm thiểu tối đa hiện tượng ảo giác (Hallucination) và loại bỏ thành công các cảnh báo giả (False Positives) dựa trên chứng cứ thực thi runtime từ Sandbox Runner.
3. **Xây dựng giải pháp kiến trúc Async Queue tối ưu:** Cho phép phản hồi webhook GitHub trong chưa đầy 15ms và duy trì thông lượng trên 100 PRs/phút.
4. **Bộ dữ liệu kiểm thử chuẩn (Ground Truth Benchmark Suite):** Đóng góp bộ mã nguồn kiểm thử `test_samples/` gồm 11 lỗi logic và bảo mật cài cắm, kèm kịch bản chấm điểm tự động đạt Precision 100%, Recall 100% và F1-Score 100%.

### 1.6. Bố cục cuốn báo cáo đồ án
Báo cáo được tổ chức thành 6 chương chính:
- **Chương 1:** Giới thiệu đề tài, tính cấp thiết, mục tiêu và phạm vi nghiên cứu.
- **Chương 2:** Trình bày cơ sở lý thuyết về Multi-Agent, DevSecOps, OWASP, Prompt Engineering và kỹ thuật Sandbox.
- **Chương 3:** Phân tích yêu cầu, thiết kế kiến trúc hệ thống, schema database, giao thức tranh luận 5 vòng và hàng đợi bất đồng bộ.
- **Chương 4:** Chi tiết hiện thực hóa các module mã nguồn và cài đặt hệ thống.
- **Chương 5:** Báo cáo kết quả thử nghiệm thực nghiệm, kiểm thử E2E, phân tích các chỉ số Precision, Recall, Throughput.
- **Chương 6:** Đánh giá tổng kết các mục tiêu đạt được, các hạn chế còn tồn tại và đề xuất định hướng phát triển trong tương lai.

---

## CHƯƠNG 2: CƠ SỞ LÝ THUYẾT VÀ CÔNG NGHỆ NỀN TẢNG

### 2.1. Chu trình DevSecOps và Tự động hóa CI/CD
DevSecOps là sự mở rộng tự nhiên của triết lý DevOps, trong đó các nguyên tắc và hoạt động an ninh thông tin được tích hợp ngay từ những bước đầu tiên của vòng đời phát triển phần mềm (SDLC). Thay vì xem an ninh là một chốt chặn kiểm duyệt độc lập diễn ra ở cuối chu kỳ phát hành, DevSecOps biến an ninh thành trách nhiệm chung của toàn bộ đội ngũ kỹ thuật.

Trong quy trình CI/CD, cơ chế **Webhook** đóng vai trò là cầu nối sự kiện (Event-driven Trigger). Mỗi khi một lập trình viên tạo hoặc cập nhật một Pull Request, nền tảng lưu trữ mã nguồn (GitHub/GitLab) sẽ bắn một HTTP POST request chứa dữ liệu biến động mã nguồn (**Git Diff**) đến máy chủ DevSecOps. Việc phân tích và phản hồi trực tiếp kết quả vào chính PR đó giúp lập trình viên khắc phục lỗi tức thì mà không cần rời khỏi môi trường làm việc quen thuộc.

### 2.2. Tổng quan về Hệ thống Đa tác tử (Multi-Agent Systems - MAS)
Một tác tử thông minh (Intelligent Agent) là một thực thể tính toán có khả năng tự chủ nhận thức môi trường, xử lý thông tin và thực hiện các hành động hướng tới mục tiêu định trước.

**Hệ thống Đa tác tử (MAS)** tập hợp nhiều tác tử có chuyên môn khác nhau, cùng tương tác và phối hợp để giải quyết một bài toán phức tạp mà một tác tử đơn lẻ không thể hoàn thành xuất sắc. Trong đề tài này, nguyên lý MAS được áp dụng để giải quyết bài toán rà soát mã nguồn:
- Thay vì yêu cầu một mô hình AI duy nhất phải vừa là lập trình viên giỏi, vừa là chuyên gia an toàn thông tin, vừa là kỹ sư kiểm thử tự động (dễ dẫn tới quá tải ngữ cảnh và xung đột mục tiêu), hệ thống chia nhỏ bài toán thành 3 vai trò độc lập:
  - **Tác tử 1 (Reviewer Agent):** Tập trung vào cấu trúc dữ liệu, thuật toán, xử lý ngoại lệ và chuẩn mực mã sạch (Clean Code).
  - **Tác tử 2 (Security Agent):** Tập trung vào mô hình hóa mối đe dọa (Threat Modeling), các vectơ tấn công tiêm nhiễm mã độc và quản lý định danh.
  - **Tác tử 3 (QA Agent):** Tập trung vào việc sinh các ca kiểm thử biên (Edge Cases), xác minh hành vi thực tế của chương trình khi chạy.

### 2.3. Mô hình Ngôn ngữ Lớn (LLMs) và Kỹ thuật Prompt Engineering
Mô hình Ngôn ngữ Lớn (như dòng mô hình Google Gemini Flash/Pro) được huấn luyện trên lượng lớn dữ liệu văn bản và mã nguồn đa ngôn ngữ, sở hữu khả năng suy luận logic và hiểu ngữ nghĩa code vượt trội. Tuy nhiên, chất lượng phản hồi của LLM phụ thuộc quyết định vào cấu trúc câu lệnh chỉ thị (**Prompt Engineering**).

Trong hệ thống, các kỹ thuật Prompt Engineering nâng cao được áp dụng:
1. **Role-Based Persona:** Định nghĩa nhân vật và thẩm quyền rõ ràng cho từng Agent trong System Instruction.
2. **Chain-of-Thought (CoT) Prompting:** Bắt buộc mô hình phải giải trình từng bước suy luận (phân tích luồng dữ liệu từ nguồn nhập liệu `source` đến đích thực thi `sink`) trước khi đưa ra kết luận về sự tồn tại của lỗ hổng.
3. **Few-Shot In-Context Learning:** Cung cấp các mẫu ví dụ cụ thể về lỗ hổng và cách khắc phục để mô hình chuẩn hóa định dạng JSON phản hồi.
4. **Inter-Agent Context Passing:** Kết quả từ Agent 1 được tóm tắt và đưa vào ngữ cảnh đầu vào của Agent 2, giúp Agent 2 nhận biết những lỗi đã được phát hiện và tập trung hoàn toàn vào an ninh.

### 2.4. Cơ chế Tranh luận & Đạt Đồng thuận (Multi-Agent Debate & Consensus)
Một trong những nhược điểm cố hữu của các mô hình LLM là xu hướng tự tin thái quá vào những kết luận sai sót (Hallucination) hoặc sinh ra các cảnh báo giả về những đoạn mã an toàn.

Nghiên cứu của Du et al. (2023) và Liang et al. (2023) đã chứng minh rằng khi cho nhiều tác tử AI phản biện chéo lẫn nhau qua nhiều vòng thảo luận, độ chính xác tổng thể tăng lên đáng kể. Hệ thống trong đề tài xây dựng **Giao thức Tranh luận 5 Vòng (5-Round Debate Protocol)**:
- **Vòng 1 (Introduction):** Mỗi Agent độc lập trình bày danh sách các vấn đề phát hiện được.
- **Vòng 2 (Cross-Validation):** Các Agent phản biện các điểm phát hiện của nhau, tìm kiếm sự liên kết giữa lỗi logic và nguy cơ an ninh.
- **Vòng 3 (Sandbox Integration):** Bổ sung kết quả thực thi kiểm thử runtime từ Agent 3 vào cuộc thảo luận để cung cấp bằng chứng thực tế khách quan.
- **Vòng 4 (False Positive Elimination):** Áp dụng các quy tắc loại trừ dựa trên mức độ tin cậy (Confidence Score), số lượng Agent đồng thuận và đặc trưng mã nguồn để gạch bỏ các cảnh báo giả.
- **Vòng 5 (Severity & Risk Alignment):** Thống nhất ma trận mức độ nghiêm trọng (Critical/High/Medium/Low) và đưa ra phán quyết cuối cùng (Approve / Request Changes).

### 2.5. Các chuẩn phân loại an toàn thông tin: OWASP Top 10 và CWE
Hệ thống chuẩn hóa toàn bộ các phát hiện bảo mật theo hai tiêu chuẩn công nghiệp uy tín nhất:
- **OWASP Top 10 (Phiên bản 2021):** Tiêu chuẩn vàng đánh giá 10 rủi ro bảo mật ứng dụng web phổ biến nhất (A01: Broken Access Control, A02: Cryptographic Failures, A03: Injection, A07: Identification and Authentication Failures...).
- **CWE (Common Weakness Enumeration):** Hệ thống phân loại mã lỗi và điểm yếu phần mềm quốc tế:
  - `CWE-89`: SQL Injection (Tiêm nhiễm lệnh SQL).
  - `CWE-79`: Cross-Site Scripting (XSS - Tiêm nhiễm mã kịch bản độc hại).
  - `CWE-798`: Use of Hard-coded Credentials (Sử dụng mật khẩu/khóa bí mật cài cứng).
  - `CWE-369`: Divide By Zero (Lỗi chia cho 0).
  - `CWE-835`: Loop with Unreachable Exit Condition ('Infinite Loop' - Vòng lặp vô hạn).
  - `CWE-193`: Off-by-one Error (Lỗi sai lệch 1 đơn vị chỉ số mảng).
  - `CWE-328`: Use of Weak Hash (Sử dụng thuật toán băm yếu không có salt).

### 2.6. Kỹ thuật Thực thi Cô lập trong Sandbox (Sandbox Execution)
Khác với việc chỉ đọc code tĩnh, việc thực thi mã nguồn để kiểm chứng lỗi tiềm ẩn nguy cơ bảo mật nghiêm trọng (mã độc có thể chiếm quyền điều khiển máy chủ). Để giải quyết vấn đề này, module `SandboxRunner` được xây dựng dựa trên cơ chế tiến trình con cô lập (**Subprocess Isolation**):
- Mỗi bộ kiểm thử được chạy trong một tiến trình riêng biệt với thư mục tạm thời (`tempfile`).
- Áp dụng cơ chế ngắt thời gian nghiêm ngặt (**Strict Timeout Limit**, mặc định 15 - 30 giây) để ngăn chặn mã nguồn chứa vòng lặp vô hạn làm treo máy chủ.
- Thu thập và phân tích toàn bộ đầu ra chuẩn (`stdout`), đầu ra lỗi (`stderr`) và mã kết thúc (`returncode`) thành cấu trúc dữ liệu tường minh phục vụ vòng tranh luận.

### 2.7. Các công nghệ và thư viện nền tảng
- **Backend Core:** Ngôn ngữ Python 3.10+, nền tảng web bất đồng bộ hiệu năng cao **FastAPI** và ASGI server **Uvicorn**.
- **Cơ sở dữ liệu & ORM:** Hệ quản trị cơ sở dữ liệu quan hệ **SQLite** (kết hợp driver bất đồng bộ `aiosqlite`), thư viện ánh xạ quan hệ đối tượng **SQLAlchemy 2.0 Async**.
- **Mô hình AI:** Google Generative AI SDK kết hợp mô hình Gemini Flash.
- **Kiểm thử tự động:** Khung kiểm thử `pytest` và `pytest-asyncio`.
- **Giao diện Web:** HTML5, CSS3 hiện đại, TailwindCSS và thư viện trực quan hóa dữ liệu **Chart.js**.

---

## CHƯƠNG 3: PHÂN TÍCH VÀ THIẾT KẾ HỆ THỐNG

### 3.1. Phân tích Yêu cầu Hệ thống
#### 3.1.1. Yêu cầu Chức năng (Functional Requirements - FR)
- **FR-01 (Webhook Ingestion):** Hệ thống có khả năng tiếp nhận sự kiện Pull Request từ GitHub và GitLab, xác thực chữ ký HMAC bảo mật và phản hồi chấp nhận trong vòng 15ms.
- **FR-02 (Multi-Agent Analysis):** Hệ thống tự động kích hoạt 3 Agent phân tích song song và tuần tự trên nội dung Git Diff.
- **FR-03 (Cross-Agent Debate):** Hệ thống tự động điều phối vòng tranh luận 5 vòng, tổng hợp đồng thuận, loại trừ False Positives và sinh Báo cáo Markdown chi tiết.
- **FR-04 (Automated Git Comment):** Hệ thống tự động đẩy bản tóm tắt kết quả phân tích lên phần bình luận của PR tương ứng. Hỗ trợ chế độ Mock/Dry-run khi chưa cấu hình token thật.
- **FR-05 (Audit Trail Database):** Lưu trữ toàn bộ lịch sử các phiên review, lịch sử đối thoại của từng Agent, nội dung từng vòng tranh luận, danh sách chi tiết lỗi và log hệ thống.
- **FR-06 (Automated FAQ & Analytics):** Thuật toán tự động phân tích database để thống kê tỷ lệ lỗi Logic vs Bảo mật, xếp hạng Top lỗ hổng và xuất danh mục FAQ hướng dẫn khắc phục kèm code mẫu.
- **FR-07 (Management Web Dashboard):** Cung cấp giao diện trực quan hiển thị biểu đồ, tra cứu FAQ, theo dõi hàng đợi async và xem lại lịch sử tranh luận của từng PR.

#### 3.1.2. Yêu cầu Phi Chức năng (Non-Functional Requirements - NFR)
- **NFR-01 (Performance & Concurrency):** Hệ thống không được làm nghẽn hoặc timeout khi nhận nhiều PR đồng thời; duy trì thông lượng xử lý trên 100 PRs/phút.
- **NFR-02 (Accuracy & Reliability):** Tỷ lệ phát hiện lỗi (Recall) trên tập kiểm chuẩn đạt 100%; tỷ lệ cảnh báo đúng (Precision) sau khi tranh luận đạt tối thiểu 90%.
- **NFR-03 (Safety & Sandboxing):** Mã nguồn kiểm thử do AI sinh ra phải được thực thi trong môi trường cô lập có giới hạn thời gian chạy, không ảnh hưởng đến hệ thống máy chủ.
- **NFR-04 (Traceability & Logging):** Toàn bộ sự kiện, độ trễ và tác vụ đều phải được ghi nhật ký (Logging) đầy đủ cả trên terminal và file log phục vụ kiểm toán.

### 3.2. Thiết kế Kiến trúc Tổng thể Hệ thống
Hệ thống được thiết kế theo kiến trúc phân tầng bất đồng bộ hướng sự kiện (**Event-Driven Async Layered Architecture**) gồm 5 tầng chính:

```
┌─────────────────────────────────────────────────────────────┐
│ 1. Presentation Layer (Giao diện Người dùng)                │
│    • Dark DevSecOps Dashboard (HTML5 / TailwindCSS)         │
│    • Chart.js Interactive Visualizations                    │
│    • Markdown Final Report / GitHub PR Comment              │
└──────────────────────────────┬──────────────────────────────┘
                               │ HTTP REST / WebSocket
┌──────────────────────────────▼──────────────────────────────┐
│ 2. API Gateway & Ingestion Layer                            │
│    • Webhook Controller (/webhook/github, /webhook/gitlab)  │
│    • RESTful Endpoints (/api/history/*, /api/analytics/*)   │
│    • Authentication & Secret Verification                   │
└──────────────────────────────┬──────────────────────────────┘
                               │ Fast Enqueue (<15ms)
┌──────────────────────────────▼──────────────────────────────┐
│ 3. Asynchronous Queue & Task Dispatcher Layer               │
│    • AsyncPRQueue (Singleton asyncio.Queue)                 │
│    • Worker Pool (3 Concurrent Background Workers)          │
│    • Latency & Throughput Monitor                           │
└──────────────────────────────┬──────────────────────────────┘
                               │ Process Task
┌──────────────────────────────▼──────────────────────────────┐
│ 4. Multi-Agent Reasoning & Orchestration Layer              │
│    • Agent 1: Code Reviewer (Logic & Clean Code)            │
│    • Agent 2: Security Specialist (OWASP & Threat Modeling) │
│    • Agent 3: QA Engineer & Sandbox Runner (Pytest Subproc) │
│    • Discussion Orchestrator (5-Round Debate Protocol)      │
│    • Final Report Generator                                 │
└──────────────────────────────┬──────────────────────────────┘
                               │ Data Persistence & Audit
┌──────────────────────────────▼──────────────────────────────┐
│ 5. Persistence & Integration Layer                          │
│    • SQLAlchemy 2.0 Async ORM + SQLite / PostgreSQL         │
│    • GitCommentService (GitHub REST v3 / GitLab v4)         │
│    • Audit Logging Engine (Console ANSI & Log Files)        │
└─────────────────────────────────────────────────────────────┘
```

### 3.3. Thiết kế Cơ sở Dữ liệu Quan hệ
Cơ sở dữ liệu của hệ thống gồm **10 thực thể bảng** được chuẩn hóa để lưu trữ toàn diện vòng đời đánh giá mã nguồn:

1. `review_sessions`: Lưu thông tin tổng quát của từng phiên rà soát (PR number, repo, tác giả, trạng thái, điểm tổng kết).
2. `pull_requests`: Quản lý thông tin chi tiết của Pull Request từ GitHub/GitLab (nhánh gốc, nhánh đích, số dòng thay đổi, review count).
3. `agent_conversations`: Lưu toàn bộ lịch sử suy luận và trao đổi của từng Agent (vai trò, nội dung, token count).
4. `discussion_rounds`: Lưu lại chi tiết 5 vòng tranh luận (vòng số, chủ đề, luận điểm của từng Agent, phán quyết và giải trình).
5. `issues` (`DetectedIssues`): Lưu thông tin chi tiết từng lỗi/lỗ hổng (tiêu đề, phân loại logic/security, severity ban đầu, agreed severity sau thảo luận, file, dòng, đề xuất sửa chữa, trạng thái false positive).
6. `test_results`: Lưu kết quả từng ca kiểm thử trong sandbox (tên test, trạng thái pass/fail, thời gian chạy, stacktrace).
7. `git_comments`: Ghi nhận nhật ký đẩy comment lên GitHub/GitLab (comment ID, URL, trạng thái dry-run/live, HTTP code).
8. `reports`: Lưu trữ nội dung toàn văn bản báo cáo Markdown cuối cùng.
9. `faq_entries`: Danh mục câu hỏi thường gặp và hướng dẫn khắc phục kèm cặp code mẫu (Code Lỗi ❌ vs Code Chuẩn ✅).
10. `system_logs`: Nhật ký kiểm toán toàn hệ thống (Audit Trail: event type, log level, module nguồn, timestamp).

### 3.4. Thiết kế Chi tiết Kịch bản Tranh luận Chéo 5 Vòng giữa 3 Agent
Thuật toán điều phối tranh luận trong `DiscussionOrchestrator` được xây dựng theo kịch bản chuẩn:

```
[ Bắt đầu Thảo Luận ]
          │
          ▼
┌───────────────────────────────────────────────────────────────┐
│ VÒNG 1: GIỚI THIỆU FINDINGS (Introduction)                    │
│ • Reviewer: Trình bày các lỗi logic & code quality            │
│ • Security: Trình bày các lỗ hổng OWASP/CWE                   │
│ • QA: Trình bày số lượng unit test đã sinh và kế hoạch chạy   │
└──────────────────────────────┬────────────────────────────────┘
          │
          ▼
┌───────────────────────────────────────────────────────────────┐
│ VÒNG 2: PHẢN BIỆN CHÉO (Cross-Agent Examination)             │
│ • Đối chiếu mã nguồn giữa phát hiện của Reviewer và Security   │
│ • Tìm kiếm mối liên kết: Lỗi logic dẫn tới lỗ hổng bảo mật    │
│ • Nâng cao độ tin cậy cho các issue được xác nhận kép         │
└──────────────────────────────┬────────────────────────────────┘
          │
          ▼
┌───────────────────────────────────────────────────────────────┐
│ VÒNG 3: TÍCH HỢP CHỨNG CỨ SANDBOX (Runtime Evidence)          │
│ • QA nạp kết quả thực thi kiểm thử từ SandboxRunner           │
│ • Các test case FAIL (ZeroDivision, IndexError, SQLi...)      │
│   được dùng làm bằng chứng thực nghiệm không thể chối cãi     │
└──────────────────────────────┬────────────────────────────────┘
          │
          ▼
┌───────────────────────────────────────────────────────────────┐
│ VÒNG 4: TRIỆT TIÊU CẢNH BÁO GIẢ (False Positive Elimination)  │
│ • Áp dụng bộ lọc 3 quy tắc:                                   │
│   - Rule 1: Issue đơn nguồn có Confidence Score < 0.40        │
│   - Rule 2: Issue mức độ INFO không gây ảnh hưởng an ninh     │
│   - Rule 3: Cảnh báo về style/khoảng trắng không phải lỗi      │
│ • Đánh dấu is_false_positive = True và loại bỏ khỏi báo cáo   │
└──────────────────────────────┬────────────────────────────────┘
          │
          ▼
┌───────────────────────────────────────────────────────────────┐
│ VÒNG 5: ĐỒNG THUẬN SEVERITY & RA QUYẾT ĐỊNH (Consensus)       │
│ • Thống nhất mức độ nghiêm trọng: Critical, High, Medium, Low │
│ • Tính điểm tổng thể (Overall Quality Score)                  │
│ • Đưa ra khuyến nghị cuối: APPROVE / REQUEST_CHANGES          │
└───────────────────────────────────────────────────────────────┘
```

### 3.5. Thiết kế Kiến trúc Hàng đợi Bất đồng bộ (Async Queue & Worker Pool)
Nhằm giải quyết nguy cơ timeout khi lưu lượng Pull Request tăng đột biến:
- Sử dụng mô hình **Producer-Consumer Pattern** với hàng đợi `asyncio.Queue`.
- Endpoint Webhook đóng vai trò là **Producer**: Tiếp nhận PR payload, tạo `task_id`, đẩy vào queue và phản hồi ngay lập tức `HTTP 202 Accepted` với độ trễ đo được chỉ từ **3ms đến 15ms**.
- Cụm **3 Concurrent Workers** đóng vai trò là **Consumer**: Chạy nền liên tục dưới dạng background task, rút lần lượt từng PR từ queue để thực hiện phân tích đa tác tử, không làm block luồng chính của FastAPI.
- Hệ thống đo lường chính xác các chỉ số:
  - $\text{Wait Time (ms)} = \text{Time Worker bắt đầu} - \text{Time Enqueue}$
  - $\text{Execution Time (ms)} = \text{Time Phân tích xong} - \text{Time Worker bắt đầu}$
  - $\text{Total Latency (ms)} = \text{Wait Time} + \text{Execution Time}$

### 3.6. Thiết kế Giao diện Quản trị Web Dashboard
Giao diện người dùng được thiết kế hiện đại theo phong cách Cyber Dark DevSecOps:
- Khung biểu đồ tổng quan tích hợp Chart.js hiển thị tỷ lệ trực quan.
- Khung xem luồng chat 5 vòng của 3 Agent với thiết kế bong bóng đối thoại và avatar chuyên biệt.
- Khung tra cứu FAQ thông minh hỗ trợ tìm kiếm theo từ khóa thời gian thực và hiển thị code so sánh trực quan.
- Bảng giám sát hiệu năng hàng đợi async hiển thị realtime trạng thái của từng Worker.

---

# CÁC CHƯƠNG TIẾP THEO (KHUNG ĐỀ CƯƠNG)

## CHƯƠNG 4: HIỆN THỰC HÓA VÀ CÀI ĐẶT HỆ THỐNG
- 4.1. Môi trường triển khai, cấu trúc thư mục và cấu hình hệ thống
- 4.2. Cài đặt chi tiết Agent 1 (Reviewer) và System Prompts
- 4.3. Cài đặt chi tiết Agent 2 (Security) và ánh xạ OWASP/CWE
- 4.4. Cài đặt chi tiết Agent 3 (QA) và module SandboxRunner
- 4.5. Cài đặt module DiscussionOrchestrator và FinalReportGenerator
- 4.6. Cài đặt GitCommentService và tích hợp GitHub/GitLab REST API
- 4.7. Cài đặt AsyncPRQueue và Worker Pool
- 4.8. Cài đặt Web Dashboard và giao tiếp RESTful APIs

## CHƯƠNG 5: THỬ NGHIỆM, ĐÁNH GIÁ VÀ BÀN LUẬN KẾT QUẢ
- 5.1. Thiết kế bộ mã nguồn mẫu kiểm chuẩn (`test_samples/` & `ground_truth.json`)
- 5.2. Kịch bản kiểm thử tự động toàn diện (`run_e2e_test.py`)
- 5.3. Kết quả đánh giá độ chính xác (Precision: 100%, Recall: 100%, F1: 100%)
- 5.4. Đánh giá hiệu năng thực tế của hàng đợi bất đồng bộ (Thông lượng ~103 PRs/phút)
- 5.5. Đánh giá hiệu quả của cơ chế loại bỏ False Positives qua tranh luận
- 5.6. Bàn luận so sánh với các công cụ SAST truyền thống và mô hình Single-Agent

## CHƯƠNG 6: KẾT LUẬN VÀ HƯỚNG PHÁT TRIỂN
- 6.1. Những kết quả nổi bật đã đạt được
- 6.2. Các hạn chế kỹ thuật hiện tại
- 6.3. Đề xuất hướng nghiên cứu và mở rộng tiếp theo (Tích hợp DAST, Hỗ trợ thêm nhiều ngôn ngữ lập trình, Tự động tạo Pull Request sửa lỗi - Auto PR Fix)

---

# TÀI LIỆU THAM KHẢO

1. **Du, Y., Li, S., Torralba, A., Tenenbaum, J. B., & Mordatch, I.** (2023). *Improving Factuality and Reasoning in Language Models through Multiagent Debate*. arXiv preprint arXiv:2305.14325.
2. **Liang, T., He, Z., Jiao, W., Wang, X., Wang, Y., Wang, R., Yang, Y., Tu, Z., & Shi, S.** (2023). *Encouraging Divergent Thinking in Large Language Models through Multi-Agent Debate*. arXiv preprint arXiv:2305.19118.
3. **Open Web Application Security Project (OWASP).** (2021). *OWASP Top 10: The Ten Most Critical Web Application Security Risks*. OWASP Foundation. https://owasp.org/Top10/
4. **The MITRE Corporation.** (2024). *Common Weakness Enumeration (CWE) Specification*. https://cwe.mitre.org/
5. **Tiangolo, S.** (2024). *FastAPI: Modern, fast (high-performance), web framework for building APIs with Python 3.8+*. https://fastapi.tiangolo.com/
6. **Bayer, M.** (2024). *SQLAlchemy: The Database Toolkit for Python*. https://www.sqlalchemy.org/
7. **Google Cloud.** (2024). *Google Generative AI Python SDK Documentation*. https://ai.google.dev/
8. **GitHub Inc.** (2024). *GitHub REST API Documentation*. https://docs.github.com/en/rest

