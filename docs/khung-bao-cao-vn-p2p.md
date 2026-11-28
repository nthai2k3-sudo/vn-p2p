# Khung báo cáo bài tập lớn vn-p2p

## Tên đề tài đề xuất

**Mô phỏng đa tác tử về tác động của bảo lãnh đến tiếp cận vốn và phân bổ tổn thất trong cho vay ngang hàng**

Phụ đề có thể dùng trên bìa. **Hiệu chỉnh theo Khảo sát mức sống dân cư Việt Nam năm 2024 và minh họa cơ chế bảo lãnh trên Ethereum Sepolia.**

## Phần đầu báo cáo

Trang bìa → Đánh giá mức độ hoàn thành của thành viên → Mục lục → Tóm tắt → Danh mục từ viết tắt → Danh mục hình → Danh mục bảng → Lời mở đầu.

Tóm tắt nêu câu hỏi về tiếp cận vốn và bên chịu lỗ, hai bộ đầu vào, ba phiên bản ABM, phép so chính V2–V3 và demo hợp đồng. Đặt trọng tâm vào kết quả đã ghép ngẫu nhiên theo tác tử và tháng.

## Chương 1. Giới thiệu bài toán

### 1.1. Bối cảnh và lý do chọn đề tài

Quỹ P2P cấp vốn từ thanh khoản chung. Người bảo lãnh có thể thay thế một phần ký quỹ phải do người vay tự khóa và nhận một phần tiền lãi, đổi lại có thể mất stake khi người vay vỡ nợ.

### 1.2. Mục tiêu và câu hỏi nghiên cứu

1. Với ngân sách người vay hiệu chỉnh theo khảo sát Việt Nam, bảo lãnh có thay đổi số người được giải ngân ít nhất một lần không?
2. Khi thêm bảo lãnh, nợ xấu của pool và lãi/lỗ của người bảo lãnh thay đổi thế nào?
3. Khi giữ nguyên quy tắc sinh số tiền vay và kéo dài kỳ hạn từ 6 lên 12 tháng, kết quả V2–V3 có đổi không?

### 1.3. Đối tượng, phạm vi và đóng góp

Giới thiệu ABM 500 tác tử, 60 tháng, đơn vị triệu VNĐ và các phiên bản V1–V3. Phạm vi thực nghiệm là mô phỏng có hiệu chỉnh một phần. Phần blockchain minh họa hai nhánh của V3 bằng token thử nghiệm và giao dịch Sepolia.

## Chương 2. Phương pháp và thiết kế mô hình

### 2.1. Cơ sở lý thuyết và các tác tử

Mô tả động cơ và trạng thái của người vay thông thường, người vay chiến lược, người cho vay và người bảo lãnh. Vẽ quy trình một tháng từ nhận thu nhập, trả nợ, nạp/rút vốn đến xét hồ sơ mới. Giải thích lãi theo utilization, ký quỹ theo điểm uy tín, stake và thứ tự bù nợ.

### 2.2. Dữ liệu và điều kiện ban đầu

So cấu hình giả định cũ với cấu hình dùng năm cặp thu nhập–chi tiêu bình quân đầu người từ bảng 5.1 và 6.7 của Khảo sát mức sống 2024. Bộ khảo sát có 80 người vay mô phỏng mỗi nhóm và dùng toàn bộ mức chi đời sống công bố. Findex Việt Nam làm mốc tham chiếu về vay vốn và khả năng chống chịu. Ghi rõ các tham số hành vi còn giả định, gồm xác suất xin vay P2P, vỡ nợ chiến lược và cách chọn người bảo lãnh.

### 2.3. Các phiên bản và tham số

| Phiên bản | Ý nghĩa |
| --- | --- |
| V1 | Lãi cố định 18%/năm, không ký quỹ và có cơ chế quay lại vay sau vỡ nợ. |
| V2 | Lãi theo utilization và uy tín, ký quỹ theo uy tín, không bảo lãnh. |
| V3 | Dùng thiết kế V2, thêm stake bảo lãnh và phân bổ phí, tổn thất theo hợp đồng mô hình. |

Phép V1–V2 đo chênh lệch của cả gói quy tắc. Phép V2–V3 là phép so chính. Trình bày mức stake tối đa 30%, phí bảo lãnh 10% tiền lãi, ngưỡng trả kỳ đầu và cú sốc thu nhập.

### 2.4. Thiết kế thí nghiệm và chỉ tiêu

Dùng 20 seed ghép theo tác tử và tháng cho hai bộ đầu vào. Chạy thêm kỳ hạn 12 tháng cho V2 và V3 trên bộ khảo sát với cùng cách sinh quy mô khoản vay. Trình bày số người vay duy nhất, số khoản giải ngân, lý do từ chối, NPL, nợ xấu pool, NAV/cổ phần, phí và stake bị mất. Phân biệt chỉ tiêu người và chỉ tiêu khoản vay.

## Chương 3. Kết quả và thảo luận

### 3.1. Kết quả V1–V3 trên hai bộ dữ liệu

Đưa bảng từ [kết quả chính](../outputs/budget_main_analysis/means.csv), chọn các dòng `reference`. Với khảo sát 2024 và kỳ hạn 6 tháng, V2 và V3 lần lượt có 228,45 và 228,25 người vay duy nhất. Tổng số khoản là 465,45 và 467,25. NPL lần lượt 8,11% và 7,97%.

### 3.2. Rào cản vay, độ nhạy và kỳ hạn

Giải thích bước kiểm tra khả năng trả kỳ đầu được thực hiện trước bước xét ký quỹ. Dùng [bảng độ nhạy](../outputs/budget_main_analysis/sensitivity.csv) và [thí nghiệm kỳ hạn](../outputs/budget_main_analysis/term_comparison_means.csv). Ở kỳ hạn 12 tháng, V2 giải ngân cho 315,75 người và V3 cho 313,15 người. V3 ít hơn ở 18/20 seed. Nợ xấu pool giảm từ 204,77 xuống 196,32 triệu đồng trong khi người bảo lãnh V3 lỗ ròng 49,85 triệu đồng. Các lượt từ chối được ghi theo điều kiện đầu tiên mà hồ sơ không đạt.

### 3.3. Dashboard và triển khai Sepolia

Một hình tab ABM, một sơ đồ luồng ba ví và hai ảnh sau giao dịch là đủ để giải thích. Hợp đồng dùng gốc 10 mVND, phần tự ký quỹ 0,75 mVND và stake 3 mVND khi điểm uy tín ban đầu là 25. Minh họa nhánh trả nợ hoàn ký quỹ và stake, nhánh quá hạn thu hai phần đó và ghi 6,25 mVND nợ xấu ở bộ số chuẩn. Đồng hồ lấy mốc từ block mở khoản vay. Kỳ hạn 4 phút và ân hạn 1 phút. Nút xử lý chỉ mở sau khi timestamp block vượt mốc 5 phút.

| Bằng chứng | Đã có |
| --- | --- |
| MockVNDT, Ethereum Sepolia | Địa chỉ `0xfed2bDE685c68F5993c7a0154a2c1c92816a4c1F`, block 12228576. [Giao dịch deploy](https://sepolia.etherscan.io/tx/0xf3e9f0304f3da188a6d78fa4467e82917901fa7897676a34a142ce23333763e1) |
| Pool V3, Ethereum Sepolia | Địa chỉ `0x1837Ea505D35E7135b96d2CAC935B8A8789a7cBB`, block 12228585. [Giao dịch deploy](https://sepolia.etherscan.io/tx/0xcae8fa28b3accb516b40cd504db4c460962756af737daef083b13033fe44169f) · [Mã nguồn xác minh](https://repo.sourcify.dev/11155111/0x1837Ea505D35E7135b96d2CAC935B8A8789a7cBB/) |
| Kiểm thử cục bộ | 9 kiểm thử ABM, 3 kiểm thử API dashboard, luồng hợp đồng trên Hardhat và kiểm thử trình duyệt với ba vai trò. |
| Mở khoản #0 | Khóa 0,75 mVND ký quỹ và 3 mVND stake. [Giao dịch](https://sepolia.etherscan.io/tx/0xc75347ff8d6d2dd73b08fc9b8ad16c1c5d2249c0521407368a3475beab922709) |
| Trả nợ khoản #0 | Hoàn 0,75 mVND ký quỹ và 3 mVND stake. Lãi và phí bảo lãnh hiển thị lần lượt là 0,000000523 và 0,000000052 mVND. [Giao dịch](https://sepolia.etherscan.io/tx/0xf3389a71538d5491b9920f4d4715a46777d50801eb0bc876f2cb71724ba6fda5) |
| Mở khoản #1 | Khóa 0,25 mVND ký quỹ và 3 mVND stake. [Giao dịch](https://sepolia.etherscan.io/tx/0x288b648fd8251b7d275aee021328cb8bc8dd3723a71dff330241008821f69887) |
| Xử lý quá hạn khoản #1 | Dùng 0,25 mVND ký quỹ và 3 mVND stake. Pool ghi nhận 6,75 mVND nợ xấu. [Giao dịch](https://sepolia.etherscan.io/tx/0x98e1ef21c3b7464b22c473701b4d07cca35d606acebf4b44ae78e933405ae691) |

Khoản #1 phù hợp với quy tắc tăng điểm từ 25 lên 35 sau khi trả hết khoản #0. Tại điểm 35, ký quỹ gốc bằng 10 × 50% × (1 − 35/100) = 3,25 mVND. Với stake 3 mVND, người vay tự khóa 0,25 mVND. Con số 6,25 mVND là kịch bản kiểm thử giữ điểm khởi đầu ở 25.

## Chương 4. Kết luận

### 4.1. Kết luận theo câu hỏi nghiên cứu

Bảo lãnh giúp một số khoản vượt kiểm tra ký quỹ. Tổng số người được vay ở V3 chưa tăng so với V2 trong hai kỳ hạn đã thử. Dư nợ xấu pool giảm ở cấu hình chính và người bảo lãnh có thể chịu lỗ ròng. Kết luận áp dụng cho điều khoản và giả định của mô hình.

### 4.2. Điểm vượt yêu cầu

Hiệu chỉnh ngân sách theo hai chỉ tiêu khảo sát, so với đầu vào cũ, ghép 20 seed, chạy kiểm tra độ nhạy và đo kết quả đồng thời cho người vay, pool và người bảo lãnh. Dashboard hiển thị cả kết quả mô phỏng và trạng thái từng giao dịch Sepolia.

### 4.3. AI hỗ trợ và phần nhóm trực tiếp thực hiện

AI hỗ trợ đọc nguồn, viết mã mô phỏng và dashboard, xây bài kiểm thử. Lượt thử đầu dùng dòng ngẫu nhiên có thể lệch giữa phiên bản. Phân tích chính ghép lại đầu vào ngẫu nhiên theo tác tử và tháng. Thành viên trực tiếp biên dịch và deploy token/pool bằng Remix IDE, cầu nối ví bằng MetaMask và chạy thử luồng dashboard. Có thể minh họa bằng tình huống thành viên phát hiện nút mở khoản vay bị khóa do biên nhận cấp quyền chưa cập nhật, sau đó dashboard được sửa để đọc lại biên nhận.

### 4.4. Hạn chế và hướng nghiên cứu

Số liệu khảo sát là bình quân theo nhóm và chỉ hiệu chỉnh phần thu nhập, chi tiêu. Xác suất xin vay, động cơ vỡ nợ và sẵn lòng bảo lãnh vẫn là tham số kịch bản. Hợp đồng dùng lãi đơn và trả một lần, trong khi mô hình Python xét kỳ trả hàng tháng.

## Tài liệu và phụ lục

- [Khảo sát mức sống dân cư năm 2024](https://www.nso.gov.vn/wp-content/uploads/2026/03/Sach-Khao-sat-muc-song-dan-cu-2024.pdf) và [Global Findex Việt Nam 2024](https://microdata.worldbank.org/catalog/7998).
- Phụ lục A gồm cây thư mục, cách chạy mô phỏng và danh sách kết quả CSV.
- Phụ lục B gồm cấu hình Remix, hàm tương tác của từng ví, địa chỉ pool/token và các hash giao dịch được sử dụng làm bằng chứng.

## Thông tin bìa và đóng góp

Để trống thông tin bìa và bảng đóng góp theo yêu cầu của nhóm. Các giao dịch thử Sepolia dùng trong báo cáo đã được ghi ở mục 3.3.
