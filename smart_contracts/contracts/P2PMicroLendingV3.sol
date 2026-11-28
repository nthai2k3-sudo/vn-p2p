// SPDX-License-Identifier: MIT
pragma solidity ^0.8.20;

interface IERC20 {
    function transfer(address, uint256) external returns (bool);
    function transferFrom(address, address, uint256) external returns (bool);
}

/// Nguyên mẫu nghiên cứu, CHƯA kiểm toán. Khớp logic ABM V3:
/// lãi kinked theo utilization, giảm theo điểm uy tín, ký quỹ CR = CRmax*(1-S/100),
/// stake bảo lãnh <= 30% gốc thay thế một phần ký quỹ. Khoản vay "bullet", lãi tuyến tính (không lãi kép).
contract P2PMicroLendingV3 {
    IERC20 public immutable token;
    address public immutable owner;

    uint256 constant BPS = 10_000;
    uint256 constant YEAR = 365 days;
    // tham số (bps/năm) – cùng giá trị mặc định với ABM
    uint256 public rBase = 400;
    uint256 public slope1 = 800;
    uint256 public slope2 = 6000;
    uint256 public uOpt = 8000;
    uint256 public gammaBpsPerPoint = 5;   // 0.05 điểm % mỗi điểm uy tín
    uint256 public aprFloor = 100;
    uint256 public crMax = 5000;
    uint256 public stakeCap = 3000;
    uint256 public reserveBps = 1000;
    uint256 public guarantorFeeBps = 1000; // % tiền lãi trả cho người bảo lãnh
    uint256 public immutable termUnitSeconds;
    uint256 public immutable gracePeriod;
    uint256 public constant DEFAULT_SCORE = 25;

    uint256 public cash;          // tiền mặt khả dụng
    uint256 public outstanding;   // dư nợ gốc
    uint256 public reserve;
    uint256 public badDebt;
    uint256 public totalShares;
    mapping(address => uint256) public shares;
    mapping(address => uint256) private _score;
    mapping(address => bool) private _scoreSet;
    mapping(address => mapping(address => uint256)) public guaranteeOffer; // guarantor => borrower => stake tối đa

    struct Loan {
        address borrower; address guarantor;
        uint256 principal; uint256 collateral; uint256 stake;
        uint64 start; uint64 due; uint32 aprBps; bool open;
    }
    Loan[] public loans;
    mapping(address => bool) public hasOpenLoan;
    mapping(address => bool) public hasDefaulted;

    uint256 private _lock = 1;
    modifier nonReentrant() { require(_lock == 1, "reentrant"); _lock = 2; _; _lock = 1; }
    modifier onlyOwner() { require(msg.sender == owner, "owner"); _; }

    event Deposited(address indexed lender, uint256 amount, uint256 sharesMinted);
    event Withdrawn(address indexed lender, uint256 amount, uint256 sharesBurned);
    event LoanOpened(uint256 indexed id, address indexed borrower, uint256 principal, uint256 aprBps, uint256 collateral, uint256 stake);
    event LoanRepaid(uint256 indexed id, uint256 interest);
    event LoanDefaulted(uint256 indexed id, uint256 loss);

    constructor(address token_, uint256 termUnitSeconds_, uint256 gracePeriodSeconds_) {
        require(termUnitSeconds_ > 0, "term unit");
        token = IERC20(token_);
        owner = msg.sender;
        termUnitSeconds = termUnitSeconds_;
        gracePeriod = gracePeriodSeconds_;
    }

    // ---------- điểm uy tín (mock oracle do owner đặt)
    function scoreOf(address a) public view returns (uint256) { return _scoreSet[a] ? _score[a] : DEFAULT_SCORE; }
    function setScore(address a, uint256 s) external onlyOwner { require(s <= 100, "score"); _score[a] = s; _scoreSet[a] = true; }

    // ---------- lãi suất
    function nav() public view returns (uint256) { return cash + outstanding; }

    function utilizationBps() public view returns (uint256) {
        uint256 t = cash + outstanding;
        return t == 0 ? 0 : outstanding * BPS / t;
    }

    function quoteAprBps(uint256 score) public view returns (uint256) {
        uint256 u = utilizationBps();
        uint256 apr = u <= uOpt
            ? rBase + u * slope1 / uOpt
            : rBase + slope1 + (u - uOpt) * slope2 / (BPS - uOpt);
        uint256 disc = gammaBpsPerPoint * score;
        return apr > disc + aprFloor ? apr - disc : aprFloor;
    }

    function requiredCollateral(address b, uint256 principal) public view returns (uint256) {
        return principal * crMax * (100 - scoreOf(b)) / (BPS * 100);
    }

    // ---------- người cho vay
    function deposit(uint256 amount) external nonReentrant {
        require(amount > 0, "amount");
        uint256 n = nav();
        uint256 minted = totalShares == 0 || n == 0 ? amount : amount * totalShares / n;
        shares[msg.sender] += minted; totalShares += minted; cash += amount;
        require(token.transferFrom(msg.sender, address(this), amount), "transfer");
        emit Deposited(msg.sender, amount, minted);
    }

    function withdraw(uint256 shareAmount) external nonReentrant {
        require(shareAmount > 0 && shares[msg.sender] >= shareAmount, "shares");
        uint256 amount = shareAmount * nav() / totalShares;
        require(amount <= cash, "insufficient liquidity");
        shares[msg.sender] -= shareAmount; totalShares -= shareAmount; cash -= amount;
        require(token.transfer(msg.sender, amount), "transfer");
        emit Withdrawn(msg.sender, amount, shareAmount);
    }

    // ---------- bảo lãnh & vay
    function offerGuarantee(address borrower, uint256 maxStake) external { guaranteeOffer[msg.sender][borrower] = maxStake; }

    function requestLoan(uint256 principal, uint256 termUnits, address guarantor, uint256 stake) external nonReentrant returns (uint256 id) {
        require(principal > 0 && termUnits > 0, "args");
        uint256 due = block.timestamp + termUnits * termUnitSeconds;
        require(due <= type(uint64).max, "due overflow");
        require(!hasDefaulted[msg.sender], "borrower defaulted");
        require(!hasOpenLoan[msg.sender], "open loan");
        require(cash >= principal, "insufficient liquidity");
        uint256 apr = quoteAprBps(scoreOf(msg.sender));
        uint256 baseColl = requiredCollateral(msg.sender, principal);
        if (guarantor != address(0)) {
            require(stake <= principal * stakeCap / BPS, "stake cap");
            require(guaranteeOffer[guarantor][msg.sender] >= stake, "no offer");
            guaranteeOffer[guarantor][msg.sender] -= stake;
        } else {
            stake = 0;
        }
        uint256 coll = baseColl > stake ? baseColl - stake : 0;
        id = loans.length;
        loans.push(Loan(msg.sender, guarantor, principal, coll, stake,
            uint64(block.timestamp), uint64(due), uint32(apr), true));
        hasOpenLoan[msg.sender] = true;
        cash -= principal; outstanding += principal;
        if (coll > 0) require(token.transferFrom(msg.sender, address(this), coll), "collateral");
        if (stake > 0) require(token.transferFrom(guarantor, address(this), stake), "stake");
        require(token.transfer(msg.sender, principal), "payout");
        emit LoanOpened(id, msg.sender, principal, apr, coll, stake);
    }

    function amountOwed(uint256 id) public view returns (uint256) {
        Loan storage l = loans[id];
        return l.principal + l.principal * l.aprBps * (block.timestamp - l.start) / (BPS * YEAR);
    }

    function repay(uint256 id) external nonReentrant {
        Loan storage l = loans[id];
        require(l.open && l.borrower == msg.sender, "loan");
        uint256 owed = amountOwed(id);
        uint256 interest = owed - l.principal;
        uint256 res = interest * reserveBps / BPS;
        uint256 fee = l.guarantor != address(0) ? interest * guarantorFeeBps / BPS : 0;
        l.open = false; hasOpenLoan[msg.sender] = false;
        outstanding -= l.principal; cash += owed - res - fee; reserve += res;
        uint256 s = scoreOf(msg.sender) + 10;
        _score[msg.sender] = s > 100 ? 100 : s; _scoreSet[msg.sender] = true;
        require(token.transferFrom(msg.sender, address(this), owed), "pay");
        if (l.collateral > 0) require(token.transfer(msg.sender, l.collateral), "refund");
        if (l.stake > 0) require(token.transfer(l.guarantor, l.stake + fee), "refund stake");
        else if (fee > 0) require(token.transfer(l.guarantor, fee), "fee");
        emit LoanRepaid(id, interest);
    }

    /// Ai cũng gọi được sau hạn + ân hạn. Thu hồi ký quỹ trước, rồi stake; phần thiếu là bad debt.
    function liquidate(uint256 id) external nonReentrant {
        Loan storage l = loans[id];
        require(l.open && block.timestamp > l.due && block.timestamp - l.due > gracePeriod, "not liquidatable");
        uint256 cUsed = l.collateral < l.principal ? l.collateral : l.principal;
        uint256 sUsed = l.stake < l.principal - cUsed ? l.stake : l.principal - cUsed;
        uint256 loss = l.principal - cUsed - sUsed;
        l.open = false; hasOpenLoan[l.borrower] = false;
        hasDefaulted[l.borrower] = true;
        outstanding -= l.principal; cash += cUsed + sUsed; badDebt += loss;
        _score[l.borrower] = 0; _scoreSet[l.borrower] = true;
        if (l.collateral > cUsed) require(token.transfer(l.borrower, l.collateral - cUsed), "refund");
        if (l.stake > sUsed) require(token.transfer(l.guarantor, l.stake - sUsed), "refund stake");
        emit LoanDefaulted(id, loss);
    }
}
