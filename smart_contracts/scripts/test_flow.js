// Hai kịch bản: (1) vay + trả đúng hạn, (2) quá hạn bị thanh lý. Chạy: npx hardhat run scripts/test_flow.js
const hre = require("hardhat");
const { rejects } = require("node:assert/strict");
const { ethers } = hre;
const E = (n) => ethers.parseEther(String(n));
const assert = (c, m) => { if (!c) throw new Error("FAIL: " + m); console.log("ok:", m); };

async function main() {
  const [owner, lender, borrower, guarantor, otherBorrower] = await ethers.getSigners();
  const T = await (await ethers.getContractFactory("MockVNDT")).deploy();
  const poolFactory = await ethers.getContractFactory("P2PMicroLendingV3");
  const P = await poolFactory.deploy(await T.getAddress(), 60, 60);
  const standardPool = await poolFactory.deploy(await T.getAddress(), 86400, 259200);
  assert(await standardPool.termUnitSeconds() === 86400n && await standardPool.gracePeriod() === 259200n,
    "cấu hình ngày giữ thời gian ân hạn ba ngày");
  const pa = await P.getAddress();
  for (const s of [lender, borrower, guarantor, otherBorrower]) { await T.mint(s.address, E(1000)); await T.connect(s).approve(pa, ethers.MaxUint256); }
  await P.connect(lender).deposit(E(500));

  // Kịch bản 1: trả đúng hạn
  await P.connect(guarantor).offerGuarantee(borrower.address, E(3));
  await P.connect(borrower).requestLoan(E(10), 4, guarantor.address, E(3));
  assert((await P.outstanding()) === E(10), "dư nợ = 10");
  await hre.network.provider.send("evm_increaseTime", [120]); await hre.network.provider.send("evm_mine");
  await P.connect(borrower).repay(0);
  assert((await P.outstanding()) === 0n, "đã trả hết");
  assert((await P.nav()) > E(500), "NAV tăng nhờ lãi");
  assert((await P.scoreOf(borrower.address)) === 35n, "điểm uy tín +10");
  const repaid = await P.loans(0);
  assert(await T.balanceOf(guarantor.address) > E(1000), "hoàn stake và trả phí bảo lãnh");
  assert(repaid.collateral === E("0.75") && await T.balanceOf(borrower.address) > E("999.99"),
    "hoàn ký quỹ, số dư chỉ giảm phần lãi");
  assert(!await P.hasDefaulted(borrower.address), "ví trả đủ không bị chặn vay lại");

  // Kịch bản 2: quá hạn -> thanh lý, stake + ký quỹ bù một phần
  await P.connect(guarantor).offerGuarantee(borrower.address, E(3));
  await P.connect(borrower).requestLoan(E(10), 4, guarantor.address, E(3));
  const loan = await P.loans(1);
  assert(loan.due - loan.start === 240n, "kỳ hạn bốn phút");
  assert(loan.collateral === E("0.25") && loan.stake === E(3), "cùng ví vay lại với ký quỹ theo điểm 35");
  const cutoff = Number(loan.due + await P.gracePeriod());
  await hre.network.provider.send("evm_setNextBlockTimestamp", [cutoff - 1]);
  await hre.network.provider.send("evm_mine");
  await rejects(P.liquidate.staticCall(1), /not liquidatable/);
  assert(!await P.hasDefaulted(borrower.address), "đúng mốc 5 phút chưa ghi nhận vỡ nợ");
  await hre.network.provider.send("evm_setNextBlockTimestamp", [cutoff]);
  await hre.network.provider.send("evm_mine");
  await rejects(P.liquidate.staticCall(1), /not liquidatable/);
  console.log("ok: từ chối xử lý trước và đúng mốc 5 phút");
  await hre.network.provider.send("evm_setNextBlockTimestamp", [cutoff + 1]);
  await P.liquidate(1);
  assert((await P.outstanding()) === 0n, "dư nợ về 0 sau thanh lý");
  assert((await P.badDebt()) === E("6.75"), "sau mốc 5 phút, pool ghi nhận đúng 6,75 mVND nợ xấu");
  assert((await P.scoreOf(borrower.address)) === 0n, "điểm uy tín về 0");
  assert(await P.hasDefaulted(borrower.address), "ví vỡ nợ bị đánh dấu");
  await P.connect(guarantor).offerGuarantee(borrower.address, E(3));
  await rejects(P.connect(borrower).requestLoan(E(10), 4, guarantor.address, E(3)), /borrower defaulted/);
  await P.connect(owner).setScore(borrower.address, 25);
  await rejects(P.connect(borrower).requestLoan(E(10), 4, guarantor.address, E(3)), /borrower defaulted/);
  console.log("ok: ví vỡ nợ bị chặn vay lại kể cả sau khi đổi điểm");
  await P.connect(guarantor).offerGuarantee(otherBorrower.address, E(3));
  await P.connect(otherBorrower).requestLoan(E(10), 4, guarantor.address, E(3));
  assert(await P.hasOpenLoan(otherBorrower.address), "ví khác đủ điều kiện vẫn vay được");
}
main().catch((e) => { console.error(e); process.exit(1); });
