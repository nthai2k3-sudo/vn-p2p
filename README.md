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

## Demo hợp đồng với mốc quá hạn 5 phút

Trong Remix, biên dịch và triển khai `MockVNDT` trước, sau đó triển khai
`P2PMicroLendingV3` với ba tham số constructor theo thứ tự:

| Tham số | Sepolia demo | Cấu hình theo ngày |
| --- | --- | --- |
| `token_` | Địa chỉ MockVNDT vừa triển khai | Địa chỉ token thử nghiệm |
| `termUnitSeconds_` | `60` | `86400` |
| `gracePeriodSeconds_` | `60` | `259200` |

Trong bản Sepolia demo, truyền `termUnits = 4` khi gọi `requestLoan`.
Hợp đồng được mở xử lý quá hạn ở block có timestamp **lớn hơn** thời điểm mở khoản vay cộng
5 phút. Thời điểm được tính theo block xác nhận, không theo lúc bấm nút ký.
Cấu hình theo ngày dùng `termUnits` là số ngày, với 3 ngày ân hạn.

Với gốc 10 mVND, điểm uy tín 25 và stake 3 mVND, người vay khóa 0,75 mVND.
Trả nợ thành công sẽ hoàn ký quỹ, hoàn stake và trả phí bảo lãnh.
Để demo bằng cùng một ví, trả đủ khoản đầu để điểm tăng lên 35, rồi mở khoản thứ hai.
Với cùng gốc và stake, khoản thứ hai khóa 0,25 mVND. Nếu xử lý quá hạn, pool thu
0,25 mVND ký quỹ và 3 mVND stake, ghi nhận 6,75 mVND nợ xấu và chặn ví đó
mở khoản mới trên pool. Trạng thái chặn tiếp tục có hiệu lực khi quản trị chỉnh điểm.
Để diễn lại sau nhánh quá hạn, cấu hình ví người vay khác và tạo đề nghị bảo lãnh cho ví đó.

Ở thư mục `smart_contracts`, chạy `npm run flow` để kiểm thử trên Hardhat cục bộ.
Script dịch thời gian blockchain thử nghiệm để kiểm tra ngay hai nhánh và biên 5 phút.

### Chạy dashboard có tab Sepolia

Từ thư mục gốc, sau khi cài dependency trong `smart_contracts`:

```powershell
npm --prefix smart_contracts run compile
node smart_contracts/scripts/export_demo_assets.cjs
py -B -m server.app
```

Mở http://127.0.0.1:8000. Tab **Mô phỏng ABM** cho chọn bộ đầu vào,
phiên bản, seed và kỳ hạn. Bảng kết quả lấy số liệu đã tổng hợp từ
`outputs/budget_main_analysis`. Tab **Demo Sepolia** cần MetaMask và một
pool đã triển khai với hai tham số thời gian 60/60. Nếu đang dùng pool cũ,
triển khai lại hợp đồng V3 đã cập nhật qua Remix và lưu địa chỉ pool mới trên dashboard.
Có thể dùng lại địa chỉ MockVNDT. Chuẩn bị vốn, đề nghị bảo lãnh và quyền chi tiêu
cho pool mới vì các trạng thái này gắn với địa chỉ pool.

1. Chuẩn bị ba tài khoản có Sepolia ETH trả phí. Sau khi lưu pool và
   kết nối ví, dùng mục **Cấp mVND thử nghiệm** để chọn ví nhận và mint
   token, chẳng hạn 100 mVND mỗi ví. Ví đang kết nối ký và trả gas.
   Số dư của ví đang chọn và ví nhận được cập nhật sau xác nhận.
2. Nhập địa chỉ pool và ba địa chỉ ví. Đổi tài khoản trong MetaMask
   theo vai trò trên màn hình. Ví lender cấp quyền rồi nạp vốn,
   ví bảo lãnh cấp quyền và đề nghị bảo lãnh, ví người vay cấp quyền
   ký quỹ và mở khoản. ID khoản vay được lấy từ biên nhận.
3. Với nhánh trả nợ, người vay cấp quyền trả rồi ký giao dịch.
   Với nhánh quá hạn, mở một khoản mới và quan sát đồng hồ.
   Nút xử lý mở sau khi một block xác nhận đã đi qua thời điểm kết thúc
   ân hạn. Có thể xem biên nhận trên explorer hoặc dán hash vào màn hình.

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
