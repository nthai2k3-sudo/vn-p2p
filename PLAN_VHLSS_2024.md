# Tích hợp Khảo sát mức sống 2024 vào vn-p2p

1. Ghi nguồn và đơn vị của hai dãy số bình quân theo nhóm thu nhập. Dùng bảng 5.1 và 6.7, dòng cả nước năm 2024. Lưu từng cặp theo triệu đồng trên đầu người mỗi tháng.
2. Giữ cấu hình cũ làm đối chứng. Với cấu hình khảo sát, gán đều 400 người vay vào năm nhóm và xáo theo seed. Mỗi hồ sơ nhận cặp thu nhập và chi tiêu của nhóm. Dùng chi tiêu công bố làm tổng chi đời sống cơ sở và đặt phần chi tùy ý cộng thêm bằng 0. Giữ quy tắc giới hạn quỹ đệm. Mô hình vẫn dùng các tỷ lệ giả định cho số dư đầu kỳ và quy mô khoản vay.
3. Chạy cả V1, V2, V3 với seed 42 để kiểm tra, rồi lặp với seed 1–10 trên hai bộ đầu vào. Giữ nguyên cú sốc, điều khoản vay và cấu hình bảo lãnh. Kiểm tra dân số ban đầu trong từng seed, bảo toàn tiền, khớp dư nợ và số dư không âm.
4. Đọc riêng từng phiên bản, rồi so chênh lệch V3 trừ V2 theo từng seed. Theo dõi số người vay duy nhất được giải ngân, tổng khoản giải ngân, lý do từ chối, nợ xấu, giá trị cổ phần, số tháng thanh khoản thấp, phí bảo lãnh và stake bị thu.
5. Dùng Findex Việt Nam làm mốc tham chiếu cho nhu cầu vay và khả năng chống chịu. Tỷ lệ đã vay trong 12 tháng không thay trực tiếp cho xác suất nộp đơn P2P mỗi tháng. Trước khi chốt kết luận, thử độ nhạy với tỷ lệ người vay chiến lược, mức sẵn lòng bảo lãnh và giả định người vay có tính đến phần stake người khác bị mất.

Nguồn: [Khảo sát mức sống dân cư Việt Nam 2024](https://www.nso.gov.vn/wp-content/uploads/2026/03/Sach-Khao-sat-muc-song-dan-cu-2024.pdf), [Findex Việt Nam 2024](https://microdata.worldbank.org/catalog/7998).

## Phân tích chính và độ nhạy

Chạy `py -B -m abm_simulation.analyze_guarantee` từ gốc dự án. Kết quả nằm trong `outputs/budget_main_analysis/`. Bản phân tích chính dùng 20 seed. Ở cùng seed, mỗi tác tử có cùng lượt rút ngẫu nhiên theo tháng cho nhu cầu, quy mô vay và hành vi gửi/rút. Người đang vay hoặc đã bị loại vẫn không được nộp đơn, nên số hồ sơ thực tế có thể khác giữa hai phiên bản.

Phép so độ nhạy thay từng yếu tố. Các lượt gồm bỏ stake, giảm stake xuống 15%, bỏ phần stake của người bảo lãnh khỏi quyết định vỡ nợ chiến lược, bỏ tác tử chiến lược, bỏ cú sốc thu nhập và cố định lãi cả V2 và V3 ở 12%. Lượt bỏ stake đồng thời kiểm tra rằng V2 và V3 khớp trên mọi chỉ số. Lãi cố định 12% là cấu hình đối chứng để kiểm tra vai trò của lãi biến đổi.

Đếm riêng số hồ sơ bị loại vì lãi suất, khả năng trả kỳ đầu, ký quỹ và thanh khoản. Mỗi hồ sơ ghi lý do đầu tiên mà nó không vượt qua. Chỉ tiêu “vượt kiểm tra ký quỹ nhờ stake” đếm các khoản đã giải ngân trong V3 mà số dư người vay lúc đó thấp hơn mức ký quỹ khi tự vay. Chỉ tiêu này đo tác dụng trực tiếp ở khâu ký quỹ. Số người được giải ngân trong toàn kỳ còn phụ thuộc diễn biến của từng phiên bản.

## Kiểm tra kỳ hạn và kết luận

Sau khi chạy phân tích chính, chạy `py -B -m abm_simulation.compare_terms`. Mô-đun đọc lại kết quả V2 và V3 kỳ hạn 6 tháng, rồi chạy thêm kỳ hạn 12 tháng trên bộ khảo sát. Giữ nguyên cách sinh số tiền vay, chi đời sống và các tham số khác. Cùng seed, tác tử và tháng có cùng số tiền đề nghị nếu phát sinh hồ sơ trong cả hai lượt. Số hồ sơ phát sinh có thể khác khi một tác tử còn khoản vay mở.

Ở kỳ hạn 6 tháng, số người được giải ngân ít nhất một lần là 228,45 ở V2 và 228,25 ở V3. Với 12 tháng, hai số lần lượt là 315,75 và 313,15. V3 cấp vốn cho ít người hơn V2 trong 18/20 seed của kịch bản 12 tháng. V3 có trung bình 1,80 khoản mỗi lượt vượt qua kiểm tra ký quỹ nhờ stake. Lượt từ chối vì lãi suất tăng từ 150,95 ở V2 lên 201,95 ở V3. Đây là lý do đầu tiên mà từng hồ sơ không vượt qua, với số hồ sơ và trạng thái vay khác nhau giữa phiên bản.

Kết luận trong phạm vi mô hình là kéo dài kỳ hạn giúp nhiều người được vay hơn ở cả hai phiên bản. Bảo lãnh gỡ rào cản ký quỹ cho một số khoản, nhưng chưa làm tăng số người vay duy nhất ở hai kỳ hạn đã thử. Ở kỳ hạn 12 tháng, V3 giảm nợ xấu tiền mặt ghi nhận của pool từ 204,77 xuống 196,32 triệu đồng. Người bảo lãnh chịu lỗ ròng trung bình 49,85 triệu đồng sau khi trừ phí thu được. Các kết quả phụ thuộc vào giả định hành vi và điều khoản trong mô phỏng.
