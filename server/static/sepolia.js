(() => {
  "use strict";
  const el = id => document.getElementById(id);
  const chainId = "0xaa36a7";
  const explorer = "https://sepolia.etherscan.io/";
  const wallet = window.ethereum;
  const eth = window.ethers;
  const keys = ["pool", "lender", "borrower", "guarantor"];
  const buttons = [...document.querySelectorAll("[data-demo-action]")];
  const labels = {
    mint: "Cấp mVND thử nghiệm", fundApprove: "Cấp quyền nạp vốn", deposit: "Nạp vốn",
    stakeApprove: "Cấp quyền khóa stake", offer: "Đề nghị bảo lãnh",
    collateralApprove: "Cấp quyền khóa ký quỹ", borrow: "Mở khoản vay",
    repayApprove: "Cấp quyền trả nợ", repay: "Trả gốc và lãi", liquidate: "Xử lý quá hạn"
  };
  const roleNames = {lender: "Người cho vay", borrower: "Người vay", guarantor: "Người bảo lãnh"};
  const roles = {
    fundApprove: "lender", deposit: "lender", stakeApprove: "guarantor",
    offer: "guarantor", collateralApprove: "borrower", borrow: "borrower",
    repayApprove: "borrower", repay: "borrower"
  };
  const principal = 10n * 10n ** 18n;
  const stake = 3n * 10n ** 18n;
  const termUnits = 4n;
  let config, account, network, state, provider, abiPromise, busy = false, revision = 0;

  function read(key, fallback) {
    try { return JSON.parse(localStorage.getItem(key)) ?? fallback; } catch { return fallback; }
  }
  function store(key, value) { localStorage.setItem(key, JSON.stringify(value)); }
  function status(text) { el("demo-status").textContent = text; }
  function historyKey(c = config) { return "vn-p2p:sepolia:" + c.pool; }
  function records(c = config) { return c ? read(historyKey(c) + ":txs", []) : []; }
  function saveRecord(c, record) {
    store(historyKey(c) + ":txs", [record, ...records(c).filter(t => t.hash !== record.hash)]);
  }
  function parseConfig() {
    const entries = keys.map(key => [key, eth.getAddress(el("demo-" + key).value.trim().toLowerCase())]);
    const values = Object.fromEntries(entries);
    if (entries.some(([, addr]) => addr === eth.ZeroAddress) ||
        new Set(entries.slice(1).map(([, addr]) => addr)).size !== 3) {
      throw Error("Nhập ba ví khác nhau và địa chỉ hợp đồng hợp lệ.");
    }
    return values;
  }
  function role(c = config) { return c && Object.keys(roleNames).find(key => c[key] === account); }
  function units(n) {
    const [whole, fraction] = eth.formatUnits(n, 18).split(".");
    const digits = fraction.slice(0, 9).replace(/0+$/, "");
    if (whole === "0" && !digits && Number(fraction)) return "< 0,000000001 mVND";
    return whole + (digits ? "," + digits : "") + " mVND";
  }
  function funding() {
    try {
      const value = eth.parseUnits(el("demo-funding").value, 18);
      return value >= principal ? value : 0n;
    } catch { return 0n; }
  }
  function mintAmount() {
    try {
      const value = eth.parseUnits(el("demo-mint-amount").value, 18);
      return value > 0n && value <= eth.MaxUint256 ? value : 0n;
    } catch { return 0n; }
  }
  function loanId() {
    const value = el("demo-loan-id").value;
    return /^\d+$/.test(value) ? BigInt(value) : null;
  }
  function chooseLoan(id, c = config) {
    const value = id === null ? "" : id.toString();
    el("demo-loan-id").value = value;
    if (c) store(historyKey(c) + ":loan", value);
  }
  function termText(seconds) {
    return new Date(Number(seconds) * 1000).toLocaleTimeString("vi-VN");
  }
  function setHistory() {
    const list = el("demo-history");
    list.replaceChildren();
    for (const entry of records()) {
      const row = document.createElement("li");
      row.textContent = entry.label + " · " + entry.status + (entry.detail ? " · " + entry.detail : "") + " ";
      if (entry.hash) {
        const a = document.createElement("a");
        a.href = explorer + "tx/" + entry.hash;
        a.textContent = "Explorer";
        a.target = "_blank";
        a.rel = "noopener";
        row.append(a);
      }
      list.append(row);
    }
  }
  function renderClock() {
    const loan = state?.loan;
    let label = "Chưa chọn khoản vay";
    if (loan && !loan.open) label = "Khoản vay đã đóng";
    if (loan?.open) {
      const end = loan.due + state.grace;
      const elapsed = BigInt(Math.max(0, Math.floor((performance.now() - state.readAt) / 1000)));
      const approx = state.timestamp + elapsed;
      if (state.timestamp > end) label = "Có thể xử lý quá hạn · Block đã qua thời gian ân hạn";
      else if (approx >= end) label = "Đã tới mốc dự kiến · Đang chờ block xác nhận";
      else {
        const grace = approx >= loan.due;
        const left = Number((grace ? end : loan.due) - approx);
        label = (grace ? "Đang ân hạn" : "Đang trong kỳ hạn") + " · khoảng "
          + Math.floor(left / 60) + ":" + String(left % 60).padStart(2, "0");
      }
    }
    el("demo-clock").textContent = label;
  }
  function render() {
    const currentRole = role();
    el("demo-account").textContent = account ? (roleNames[currentRole] || "Ví khác") + " · " + account : "Chưa kết nối ví";
    el("demo-wallet-balance").textContent = state?.walletBalance !== null && state?.walletBalance !== undefined
      ? "Số dư ví đang chọn · " + units(state.walletBalance) : "";
    const mintRole = el("demo-mint-role").value;
    el("demo-mint-balance").textContent = state
      ? "Số dư ví nhận · " + roleNames[mintRole] + " · " + units(state.balances[mintRole])
      : "Lưu cấu hình pool để đọc số dư mVND.";
    const explorerLink = el("demo-explorer");
    explorerLink.hidden = !config;
    if (config) explorerLink.href = explorer + "address/" + config.pool;
    const available = Boolean(state?.compatible && account && network === chainId && !busy &&
      !records().some(t => t.status === "Đã gửi"));
    const amount = funding();
    const gates = state ? {
      mint: state.isMockToken && mintAmount() > 0n,
      fundApprove: amount > 0n && state.balances.lender >= amount,
      deposit: amount > 0n && state.balances.lender >= amount && state.allowances.lender >= amount,
      stakeApprove: state.balances.guarantor >= stake,
      offer: state.balances.guarantor >= stake && state.allowances.guarantor >= stake,
      collateralApprove: !state.defaulted && !state.open && state.collateral > 0n && state.balances.borrower >= state.collateral,
      borrow: !state.defaulted && !state.open && state.cash >= principal && state.offer >= stake &&
        state.allowances.guarantor >= stake && state.balances.guarantor >= stake &&
        state.balances.borrower >= state.collateral && state.allowances.borrower >= state.collateral,
      repayApprove: state.loan?.open && state.balances.borrower >= state.owed,
      repay: state.loan?.open && state.balances.borrower >= state.owed && state.allowances.borrower >= state.owed,
      liquidate: state.loan?.open && state.timestamp > state.loan.due + state.grace
    } : {};
    for (const b of buttons) {
      const action = b.dataset.demoAction;
      b.disabled = !available || !gates[action] || (action in roles && roles[action] !== currentRole);
    }
    const next = el("demo-next");
    if (!state?.compatible || network !== chainId) next.textContent = "";
    else if (state.defaulted) next.textContent = "Đã vỡ nợ · Ví người vay bị chặn mở khoản mới trên pool này.";
    else if (state.open) next.textContent = state.loan?.open
      ? (gates.liquidate ? "Bước tiếp theo · Một ví kết nối có thể ký xử lý quá hạn."
        : "Bước tiếp theo · Ví người vay có thể trả nợ hoặc chờ qua ân hạn.")
      : "Bước tiếp theo · Nhập ID khoản vay đang mở.";
    else if (state.cash < principal) next.textContent = state.balances.lender < principal && state.isMockToken
      ? "Bước tiếp theo · Cấp mVND thử nghiệm cho ví người cho vay."
      : "Bước tiếp theo · Ví người cho vay cấp quyền và nạp vốn.";
    else if (state.offer < stake || state.allowances.guarantor < stake || state.balances.guarantor < stake) {
      next.textContent = "Bước tiếp theo · Ví người bảo lãnh chuẩn bị stake và đề nghị bảo lãnh.";
    } else next.textContent = "Bước tiếp theo · Ví người vay cấp quyền ký quỹ nếu cần và mở khoản vay.";
    for (const id of ["demo-refresh", "demo-read-loan", "demo-check-hash", "demo-connect", "demo-network"]) {
      el(id).disabled = busy || !wallet;
    }
    el("demo-settings").querySelector("button").disabled = busy;
    const cards = el("demo-metrics");
    cards.replaceChildren();
    if (state) {
      const entries = [
        ["Tiền mặt pool", units(state.cash)], ["Dư nợ gốc", units(state.outstanding)],
        ["Nợ xấu pool", units(state.badDebt)], ["Điểm uy tín", state.score],
        ["APR báo giá", Number(state.apr) / 100 + "%"], ["Ký quỹ gốc", units(state.baseCollateral)],
        ["Người vay phải khóa", units(state.collateral)], ["Stake đã đề nghị", units(state.offer)]
      ];
      for (const name of Object.keys(roleNames)) entries.push(["Số dư " + roleNames[name].toLowerCase(), units(state.balances[name])]);
      if (state.loan) entries.push(["APR đã khóa", Number(state.loan.aprBps) / 100 + "%"],
        ["Ký quỹ đã khóa khi mở", units(state.loan.collateral)], ["Stake đã khóa khi mở", units(state.loan.stake)],
        ["Đến hạn", termText(state.loan.due)], ["Qua ân hạn", termText(state.loan.due + state.grace)],
        ["Phải trả", state.loan.open ? units(state.owed) : "Đã đóng"]);
      for (const [title, value] of entries) {
        const card = document.createElement("div");
        card.className = "card";
        const small = document.createElement("small"), b = document.createElement("b");
        small.textContent = title; b.textContent = value; card.append(small, b); cards.append(card);
      }
    }
    renderClock();
    setHistory();
  }

  async function readContracts(c) {
    if (!eth) throw Error("Chưa có ethers. Chạy lệnh xuất tệp demo trong README.");
    abiPromise ??= fetch("/demo-assets/contracts.json").then(r => {
      if (!r.ok) throw Error("Chưa xuất ABI demo. Xem README.");
      return r.json();
    }).catch(error => { abiPromise = undefined; throw error; });
    const abi = await abiPromise;
    if (await provider.getCode(c.pool) === "0x") throw Error("Địa chỉ pool chưa có hợp đồng trên mạng này.");
    const pool = new eth.Contract(c.pool, abi.P2PMicroLendingV3, provider);
    if (!pool.interface.hasFunction("hasDefaulted")) throw Error("ABI demo cần được xuất lại. Xem lệnh trong README.");
    const tokenAddress = await pool.token();
    if (await provider.getCode(tokenAddress) === "0x") throw Error("Địa chỉ token của pool chưa có hợp đồng.");
    return {pool, token: new eth.Contract(tokenAddress, abi.MockVNDT, provider)};
  }

  async function refresh(announce = false) {
    const request = ++revision, c = config;
    if (!wallet || !eth) { render(); return; }
    try {
      const [chain, accounts] = await Promise.all([
        wallet.request({method: "eth_chainId"}), wallet.request({method: "eth_accounts"})
      ]);
      if (request !== revision) return;
      network = chain;
      account = accounts[0] ? eth.getAddress(accounts[0]) : undefined;
      if (chain !== chainId || !c) {
        state = undefined;
        if (c && chain !== chainId) status("Chọn mạng Ethereum Sepolia trong MetaMask.");
        render();
        return;
      }
      provider ??= new eth.BrowserProvider(wallet, Number(chainId), {cacheTimeout: -1});
      const {pool, token} = state?.pool && state.config === c ? state : await readContracts(c);
      const recovered = [];
      for (const record of records(c).filter(t => t.status === "Đã gửi")) {
        const receipt = await provider.getTransactionReceipt(record.hash).catch(() => null);
        if (request !== revision) return;
        if (receipt) {
          const priorId = record.loanId != null ? BigInt(record.loanId) : loanId();
          const priorLoan = priorId === null ? null : await pool.loans(priorId).catch(() => null);
          if (request !== revision) return;
          recovered.push(receiptRecord(c, {pool, loan: priorLoan, id: priorId}, record, receipt));
        }
      }
      const id = loanId();
      const [block, unit, grace, cash, outstanding, badDebt, open, defaulted, score, baseCollateral, offer, decimals, symbol] = await Promise.all([
        provider.getBlock("latest"), pool.termUnitSeconds(), pool.gracePeriod(), pool.cash(),
        pool.outstanding(), pool.badDebt(), pool.hasOpenLoan(c.borrower),
        pool.hasDefaulted(c.borrower).catch(error => {
          if (error.code === "CALL_EXCEPTION" || error.code === "BAD_DATA") {
            throw Error("Pool này chưa hỗ trợ chặn ví vỡ nợ. Hãy cấu hình địa chỉ bản V3 mới theo README.");
          }
          throw error;
        }),
        pool.scoreOf(c.borrower),
        pool.requiredCollateral(c.borrower, principal), pool.guaranteeOffer(c.guarantor, c.borrower),
        token.decimals(), token.symbol().catch(() => null)
      ]);
      const reads = Object.keys(roleNames).map(async key => [
        key, await token.balanceOf(c[key]), await token.allowance(c[key], c.pool)
      ]);
      const [apr, balances, loan, walletBalance] = await Promise.all([
        pool.quoteAprBps(score), Promise.all(reads),
        id === null ? null : pool.loans(id).catch(() => null),
        account ? token.balanceOf(account) : null
      ]);
      const selected = loan && loan.borrower === c.borrower ? loan : null;
      const owed = selected?.open ? await pool.amountOwed(id) : 0n;
      if (request !== revision) return;
      state = {
        config: c, pool, token, grace, cash, outstanding, badDebt, open, defaulted, score, baseCollateral, offer, apr, owed,
        loan: selected, id, collateral: baseCollateral > stake ? baseCollateral - stake : 0n,
        balances: Object.fromEntries(balances.map(([key, balance]) => [key, balance])),
        allowances: Object.fromEntries(balances.map(([key, , allowance]) => [key, allowance])),
        readAt: performance.now(), timestamp: BigInt(block.timestamp),
        walletBalance, isMockToken: symbol === "mVND",
        compatible: unit === 60n && grace === 60n && decimals === 18n
      };
      if (!state.compatible) status("Wizard yêu cầu đơn vị 60 giây, ân hạn 60 giây và token 18 chữ số thập phân.");
      else if (records(c).some(t => t.status === "Đã gửi")) status("Giao dịch đã gửi vẫn đang chờ biên nhận. Trang sẽ tự kiểm tra lại.");
      else if (recovered.length) {
        const last = recovered[0];
        status(last.label + " · " + last.status + ". Đã tải lại số dư và quyền chi token.");
      } else if (id !== null && !selected && open) status("Không tìm thấy khoản vay thuộc ví người vay đã cấu hình.");
      else if (announce) status(open && !selected ? "Ví này có khoản vay đang mở. Nhập ID để tiếp tục." :
        !account ? "Đã đọc hợp đồng. Kết nối ví để ký." : "Đã đọc trạng thái Sepolia. Chọn đúng ví cho bước cần ký.");
      render();
    } catch (error) {
      if (request !== revision) return;
      state = undefined;
      status(error.shortMessage || error.message);
      render();
    }
  }

  function receiptRecord(c, snapshot, record, receipt) {
    const poolLogs = receipt.logs.filter(log => log.address.toLowerCase() === c.pool.toLowerCase());
    for (const log of poolLogs) {
      let event;
      try { event = snapshot.pool.interface.parseLog(log); } catch { continue; }
      if (event?.name === "LoanOpened" && event.args.borrower === c.borrower) {
        record.detail = "Khoản #" + event.args.id + " · ký quỹ " + units(event.args.collateral) + " · stake " + units(event.args.stake);
        if (c === config) chooseLoan(event.args.id, c);
      }
      if (event?.name === "LoanRepaid") {
        const interest = event.args.interest;
        record.detail = "Khoản #" + event.args.id + " · lãi " + units(interest);
        if (snapshot.loan && event.args.id === snapshot.id) {
          record.detail += " · hoàn ký quỹ " + units(snapshot.loan.collateral) + " · hoàn stake " + units(snapshot.loan.stake)
            + " · phí bảo lãnh " + units(snapshot.loan.guarantor !== eth.ZeroAddress ? interest / 10n : 0n);
        }
      }
      if (event?.name === "LoanDefaulted") {
        record.detail = "Khoản #" + event.args.id + " · nợ xấu " + units(event.args.loss);
        if (snapshot.loan && event.args.id === snapshot.id) {
          const l = snapshot.loan, collateral = l.collateral < l.principal ? l.collateral : l.principal;
          const stakeUsed = l.principal - collateral - event.args.loss;
          record.detail += " · dùng ký quỹ " + units(collateral) + " · dùng stake " + units(stakeUsed);
        }
      }
    }
    record.status = receipt.status === 1 ? "Đã xác nhận" : "Giao dịch thất bại";
    saveRecord(c, record);
    return record;
  }

  async function run(action) {
    const button = buttons.find(b => b.dataset.demoAction === action);
    if (busy || button.disabled) return;
    const snapshot = state, c = config, signerAddress = account;
    const name = labels[action];
    const recipientRole = el("demo-mint-role").value;
    const mint = mintAmount();
    let record;
    busy = true;
    ++revision;
    status("Đang chờ ký · " + name);
    render();
    try {
      const chain = await wallet.request({method: "eth_chainId"});
      const signer = await provider.getSigner(signerAddress);
      if (chain !== chainId || signer.address !== signerAddress) throw Error("Ví hoặc mạng đã thay đổi.");
      const pool = snapshot.pool.connect(signer), token = snapshot.token.connect(signer);
      const amount = funding();
      const actions = {
        mint: () => token.mint(c[recipientRole], mint),
        fundApprove: () => token.approve(c.pool, amount), deposit: () => pool.deposit(amount),
        stakeApprove: () => token.approve(c.pool, stake), offer: () => pool.offerGuarantee(c.borrower, stake),
        collateralApprove: () => token.approve(c.pool, snapshot.collateral),
        borrow: () => pool.requestLoan(principal, termUnits, c.guarantor, stake),
        repayApprove: () => token.approve(c.pool, snapshot.owed + principal / 1000n),
        repay: () => pool.repay(snapshot.id), liquidate: () => pool.liquidate(snapshot.id)
      };
      const tx = await actions[action]();
      record = {hash: tx.hash, label: name, status: "Đã gửi"};
      if (snapshot.id !== null) record.loanId = snapshot.id.toString();
      if (action === "mint") record.detail = roleNames[recipientRole] + " · " + units(mint);
      saveRecord(c, record);
      status(name + " · Đã gửi, đang chờ xác nhận.");
      render();
      const receipt = await tx.wait(1, 60000);
      if (receipt) status(name + " · " + receiptRecord(c, snapshot, record, receipt).status);
    } catch (error) {
      if (record && error.code === "TRANSACTION_REPLACED" && error.replacement && error.receipt) {
        saveRecord(c, {...record, status: "Đã được thay thế"});
        const replacement = {...record, label: "Giao dịch thay thế", hash: error.replacement.hash};
        receiptRecord(c, snapshot, replacement, error.receipt);
      } else if (record && error.receipt) receiptRecord(c, snapshot, record, error.receipt);
      status(name + " · " + (error.code === "ACTION_REJECTED" ? "Đã từ chối ký." :
        error.code === "TIMEOUT" ? "Còn chờ xác nhận. Dùng hash giao dịch để kiểm tra lại." :
        error.shortMessage || error.message));
    } finally {
      await refresh();
      busy = false;
      render();
    }
  }

  async function walletAction(method, params) {
    try { await wallet.request({method, ...(params ? {params} : {})}); await refresh(true); }
    catch (error) { status(error.message); }
  }
  el("demo-connect").onclick = () => walletAction("eth_requestAccounts");
  el("demo-network").onclick = () => walletAction("wallet_switchEthereumChain", [{chainId}]);
  el("demo-refresh").onclick = () => refresh(true);
  el("demo-funding").oninput = render;
  el("demo-mint-role").onchange = render;
  el("demo-mint-amount").oninput = render;
  el("demo-read-loan").onclick = () => { chooseLoan(loanId()); state = undefined; render(); refresh(true); };
  el("demo-loan-id").onchange = el("demo-read-loan").onclick;
  el("demo-settings").onsubmit = event => {
    event.preventDefault();
    try {
      if (!eth) throw Error("Chưa có thư viện ethers. Xem README.");
      config = parseConfig(); state = undefined;
      store("vn-p2p:sepolia:config", config);
      el("demo-loan-id").value = read(historyKey() + ":loan", "");
      render();
      refresh(true);
    } catch (error) { status(error.shortMessage || error.message); }
  };
  el("demo-check-hash").onclick = async () => {
    const hash = el("demo-hash").value.trim(), c = config, snapshot = state;
    if (!/^0x[0-9a-f]{64}$/i.test(hash) || !snapshot || network !== chainId) {
      status("Nhập hash hợp lệ và kết nối đúng pool trên Sepolia."); return;
    }
    try {
      const receipt = await provider.getTransactionReceipt(hash);
      if (!receipt) { status("Chưa tìm thấy biên nhận. Giao dịch có thể còn chờ."); return; }
      const known = records(c).find(row => row.hash.toLowerCase() === hash.toLowerCase());
      if (!known && receipt.to?.toLowerCase() !== c.pool.toLowerCase()) throw Error("Biên nhận không thuộc pool đã cấu hình.");
      const result = receiptRecord(c, snapshot, known || {hash, label: "Đọc biên nhận"}, receipt);
      status(result.label + " · " + result.status);
      await refresh();
    } catch (error) { status(error.shortMessage || error.message); }
  };
  buttons.forEach(button => button.onclick = () => run(button.dataset.demoAction));
  config = read("vn-p2p:sepolia:config", undefined);
  if (config) {
    for (const key of keys) el("demo-" + key).value = config[key] || "";
    el("demo-loan-id").value = read(historyKey() + ":loan", "");
  }
  if (wallet?.on) {
    wallet.on("accountsChanged", () => { state = undefined; render(); refresh(true); });
    wallet.on("chainChanged", () => { provider = undefined; state = undefined; render(); refresh(true); });
  }
  setInterval(renderClock, 1000);
  setInterval(() => { if (config && !busy && !el("sepolia-view").hidden) refresh(); }, 5000);
  render();
  if (!wallet) status("Mở trang bằng trình duyệt có MetaMask để ký giao dịch.");
  else if (config) refresh(true);
})();
