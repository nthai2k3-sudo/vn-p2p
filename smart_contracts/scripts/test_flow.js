// Hai kịch bản: (1) vay + trả đúng hạn, (2) quá hạn bị thanh lý. Chạy: npx hardhat run scripts/test_flow.js
const hre = require("hardhat");
const { ethers } = hre;
const E = (n) => ethers.parseEther(String(n));
const assert = (c, m) => { if (!c) throw new Error("FAIL: " + m); console.log("ok:", m); };

async function main() {
  const [owner, lender, borrower, guarantor] = await ethers.getSigners();
  const T = await (await ethers.getContractFactory("MockVNDT")).deploy();
  const P = await (await ethers.getContractFactory("P2PMicroLendingV3")).deploy(await T.getAddress());
  const pa = await P.getAddress();
  for (const s of [lender, borrower, guarantor]) { await T.mint(s.address, E(1000)); await T.connect(s).approve(pa, ethers.MaxUint256); }
  await P.connect(lender).deposit(E(500));

  // Kịch bản 1: trả đúng hạn
  await P.connect(guarantor).offerGuarantee(borrower.address, E(3));
  await P.connect(borrower).requestLoan(E(10), 30, guarantor.address, E(3));
  assert((await P.outstanding()) === E(10), "dư nợ = 10");
  await hre.network.provider.send("evm_increaseTime", [20 * 86400]); await hre.network.provider.send("evm_mine");
  await P.connect(borrower).repay(0);
  assert((await P.outstanding()) === 0n, "đã trả hết");
  assert((await P.nav()) > E(500), "NAV tăng nhờ lãi");
  assert((await P.scoreOf(borrower.address)) === 35n, "điểm uy tín +10");

  // Kịch bản 2: quá hạn -> thanh lý, stake + ký quỹ bù một phần
  await P.connect(guarantor).offerGuarantee(borrower.address, E(3));
  await P.connect(borrower).requestLoan(E(10), 30, guarantor.address, E(3));
  await hre.network.provider.send("evm_increaseTime", [40 * 86400]); await hre.network.provider.send("evm_mine");
  await P.liquidate(1);
  assert((await P.outstanding()) === 0n, "dư nợ về 0 sau thanh lý");
  assert((await P.badDebt()) > 0n, "ghi nhận bad debt phần thiếu");
  assert((await P.scoreOf(borrower.address)) === 0n, "điểm uy tín về 0");
}
main().catch((e) => { console.error(e); process.exit(1); });
