# Vietnam P2P Micro-Lending – ABM + Smart Contract (bản làm lại)

Nguyên mẫu nghiên cứu: mô phỏng 500 tác nhân × 60 tháng so sánh 3 thiết kế pool cho vay P2P, kèm hợp đồng Solidity cho V3
và dashboard xem mô hình chạy thật. Đơn vị tiền: **triệu VNĐ**; 1 bước = 1 tháng = 30 ngày.

| | Lãi suất | Ký quỹ | Bảo lãnh |
|---|---|---|---|
| V1 | cố định 18%/năm | không | không; người vỡ nợ được vay lại sau 6 tháng (không có danh tính) |
| V2 | kinked theo utilization, trừ 0,05 điểm % mỗi điểm uy tín (sàn 1%) | CR = 50%·(1−S/100) | không; vỡ nợ bị cấm vay vĩnh viễn |
| V3 | như V2 | stake của lender bảo lãnh ≤ 30% gốc, **thay** một phần ký quỹ | có, người bảo lãnh nhận 10% tiền lãi và chịu lỗ trước pool |

## Chạy
```
python -m venv .venv && .venv\Scripts\activate      # macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
python -m tests.test_model                           # hoặc: pytest
python -m abm_simulation.run_experiment --multi      # ghi outputs/: monthly_results.csv, summary.csv, multi_seed_summary.csv, comparison_dashboard.png
python -m server.app                                 # mở http://127.0.0.1:8000
cd smart_contracts && npm install && npx hardhat compile && npx hardhat run scripts/test_flow.js
```
Dashboard không cần Node/npm (một file HTML + server thư viện chuẩn).

## Luồng một tháng
1. **earn**: nhận thu nhập (tháng 30–35: 70% người vay bị giảm 50%), trả chi phí sống, chi tiêu một phần thặng dư; đệm tiền tối đa 1,5 tháng thu nhập.
2. **service_loan**: trả gốc + lãi hàng tháng; thiếu tiền 2 tháng liên tiếp thì vỡ nợ. Người vay *chiến lược* vỡ nợ chủ động khi dư nợ > ký quỹ + stake + giá trị uy tín (0,5 tháng thu nhập).
3. **lender_actions**: lender rút (nếu pool đủ tiền mặt) hoặc gửi thêm.
4. **seek_loan**: người vay xin vay nếu lãi ≤ mức chấp nhận, trả kỳ đầu ≤ 60% thặng dư, đủ tiền ký quỹ và pool còn tiền.

## Công thức
- Utilization `U = B/(C+B)`
- Lãi vay: `U ≤ Uopt`: `Rbase + U/Uopt·Slope1 − γS`; `U > Uopt`: `Rbase + Slope1 + (U−Uopt)/(1−Uopt)·Slope2 − γS`, sàn 1%.
  Mặc định: Rbase 4%, Slope1 8%, Slope2 60%, Uopt 80%, γ = 0,0005 (xem `abm_simulation/params.py`). Tại U = 100%, S = 0 lãi là 72%.
- Ký quỹ `CR = 50%·(1 − S/100)`; điểm uy tín: +10 khi trả xong, về 0 khi vỡ nợ, khởi đầu 25.
- Lãi gửi (công thức) `lãi vay bình quân × U × (1 − 10%)`; **lãi gửi thực tế** = biến động NAV/cổ phần trong tháng, quy năm.
- **NPL tích lũy** = gốc đã vỡ nợ / gốc đã giải ngân tích lũy. **Nợ quá hạn hiện tại** = dư nợ của khoản đang trễ / tổng dư nợ.
- **TVL** = tiền mặt + dư nợ + ký quỹ/stake đang khóa. **NAV/cổ phần** = (tiền mặt + dư nợ)/số cổ phần: đây là lợi nhuận thực của người cho vay (<1 là lỗ vốn).

## Cách đọc kết quả
- **NAV/cổ phần** là chỉ số quan trọng nhất: pool có làm lender mất vốn không.
- **Utilization ≈ 100% kéo dài + thanh khoản ~0** = lender không rút được tiền (rủi ro thanh khoản), dù NPL nhìn thấp.
- NPL tích lũy chỉ tăng (mẫu số cộng dồn); xem **nợ quá hạn hiện tại** để thấy tác động tức thời của cú sốc.
- V3 phải đọc cùng `guarantor_loss`: pool trông ổn vì rủi ro đã chuyển sang người bảo lãnh.
- Dashboard: mỗi chấm là một agent (xanh dương = lender, xanh lá = vay trung thực, vàng = vay chiến lược, viền đỏ = đang vay, nâu đỏ = đã vỡ nợ). Bấm vào chấm để xem số dư, khoản vay, ký quỹ, điểm uy tín thật từ mô hình.
  Dòng "Kiểm tra bảo toàn tiền" phải luôn hiện ✔.

## Những lỗi của bản cũ đã sửa (theo ảnh chạy thử)
- Pool cho vay hết tiền ngay tháng 1, rồi TVL tụt 1317 → 87 và Debt về 0 ở tháng 30: kế toán dư nợ/ký quỹ không nhất quán. Bản này có kiểm tra bất biến `money_gap`, `debt_gap` mỗi lần chạy và trong test.
- Agent 348 giữ nguyên số dư/thu nhập suốt 60 tháng: giờ trạng thái cập nhật mỗi tháng.
- V2 và V3 cho số liệu giống hệt: giờ V3 có cơ chế bảo lãnh riêng (test `test_v2_and_v3_differ`).
- Lãi gửi bằng 0 khi pool đã cho vay hết và công thức không khớp hiển thị: giờ có cả lãi gửi theo công thức lẫn thực tế.
- Người vay không bị giới hạn tiền ký quỹ/khả năng trả nợ: nay có DTI, kiểm tra ký quỹ, từ chối vì thiếu thanh khoản (đếm riêng).

## Giới hạn quan trọng
- **Mọi tham số hành vi là giả định**, không phải số liệu thật của Việt Nam. Kết quả cho thấy cơ chế hoạt động ra sao *dưới các giả định đó*; đừng trích như thực nghiệm. Hãy thử đổi `params.py` (tỷ lệ chiến lược, cú sốc, `rep_cost_months`) và chạy `--multi`.
- Kết quả V1 sụp đổ phụ thuộc mạnh vào giả định "vỡ nợ rồi vay lại sau 6 tháng" và 10% người vay chiến lược.
- Hợp đồng Solidity: chưa kiểm toán, token là mock, không KYC/AML/oracle; **không dùng để huy động hay cho vay thật**. Lãi 180–360%/năm của tín dụng đen chỉ là dải giả định để so sánh.
