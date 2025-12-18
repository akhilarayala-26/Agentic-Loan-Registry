// SPDX-License-Identifier: MIT
pragma solidity ^0.8.19;

/**
 * @title RiskRegistry
 * @notice Cross-Institution Loan Risk Registry on Avalanche Fuji
 * @dev Allows multiple institutions to share anonymized loan risk intelligence
 */
contract RiskRegistry {
    
    // ============ Enums ============
    
    enum Role { NONE, BANK, AUDITOR, REGULATOR }
    enum RiskLevel { NONE, LOW, MEDIUM, HIGH, CRITICAL }
    
    // ============ Structs ============
    
    struct Institution {
        string name;
        Role role;
        address addr;
        uint256 registeredAt;
        bool isActive;
        uint256 flagCount;
    }
    
    struct RiskFlag {
        bytes32 loanHash;
        RiskLevel riskLevel;
        string reason;
        address flaggedBy;
        string institutionName;
        uint256 timestamp;
    }
    
    struct AuditRecord {
        bytes32 auditHash;
        string summary;
        address auditor;
        uint256 timestamp;
        uint256 loansAnalyzed;
        uint256 criticalCount;
        uint256 highRiskCount;
    }
    
    // ============ State Variables ============
    
    address public owner;
    uint256 public institutionCount;
    uint256 public totalFlags;
    uint256 public totalAudits;
    
    // Mappings
    mapping(address => Institution) public institutions;
    mapping(bytes32 => RiskFlag[]) public loanRiskHistory;
    mapping(bytes32 => RiskLevel) public currentRiskLevel;
    mapping(bytes32 => AuditRecord) public audits;
    
    // Arrays for enumeration
    address[] public institutionAddresses;
    bytes32[] public flaggedLoans;
    bytes32[] public auditHashes;
    
    // ============ Events ============
    
    event InstitutionRegistered(
        address indexed addr,
        string name,
        Role role,
        uint256 timestamp
    );
    
    event LoanRiskFlagged(
        bytes32 indexed loanHash,
        RiskLevel riskLevel,
        string reason,
        address indexed flaggedBy,
        uint256 timestamp
    );
    
    event AuditLogged(
        bytes32 indexed auditHash,
        string summary,
        address indexed auditor,
        uint256 loansAnalyzed,
        uint256 criticalCount,
        uint256 timestamp
    );
    
    // ============ Modifiers ============
    
    modifier onlyOwner() {
        require(msg.sender == owner, "Only owner");
        _;
    }
    
    modifier onlyRegistered() {
        require(institutions[msg.sender].isActive, "Not a registered institution");
        _;
    }
    
    // ============ Constructor ============
    
    constructor() {
        owner = msg.sender;
    }
    
    // ============ Institution Management ============
    
    /**
     * @notice Register a new institution
     * @param addr Address of the institution
     * @param name Name of the institution
     * @param role Role (1=BANK, 2=AUDITOR, 3=REGULATOR)
     */
    function registerInstitution(
        address addr,
        string memory name,
        Role role
    ) external onlyOwner {
        require(addr != address(0), "Invalid address");
        require(bytes(name).length > 0, "Name required");
        require(role != Role.NONE, "Invalid role");
        require(!institutions[addr].isActive, "Already registered");
        
        institutions[addr] = Institution({
            name: name,
            role: role,
            addr: addr,
            registeredAt: block.timestamp,
            isActive: true,
            flagCount: 0
        });
        
        institutionAddresses.push(addr);
        institutionCount++;
        
        emit InstitutionRegistered(addr, name, role, block.timestamp);
    }
    
    /**
     * @notice Self-register as an institution (demo mode)
     */
    function selfRegister(string memory name, Role role) external {
        require(bytes(name).length > 0, "Name required");
        require(role != Role.NONE, "Invalid role");
        require(!institutions[msg.sender].isActive, "Already registered");
        
        institutions[msg.sender] = Institution({
            name: name,
            role: role,
            addr: msg.sender,
            registeredAt: block.timestamp,
            isActive: true,
            flagCount: 0
        });
        
        institutionAddresses.push(msg.sender);
        institutionCount++;
        
        emit InstitutionRegistered(msg.sender, name, role, block.timestamp);
    }
    
    // ============ Risk Flagging ============
    
    /**
     * @notice Flag a loan with a risk level
     * @param loanHash Anonymized hash of the loan identifier
     * @param riskLevel Risk level (1=LOW, 2=MEDIUM, 3=HIGH, 4=CRITICAL)
     * @param reason Brief reason for the flag
     */
    function flagLoanRisk(
        bytes32 loanHash,
        RiskLevel riskLevel,
        string memory reason
    ) external onlyRegistered {
        require(loanHash != bytes32(0), "Invalid loan hash");
        require(riskLevel != RiskLevel.NONE, "Invalid risk level");
        require(bytes(reason).length <= 200, "Reason too long");
        
        Institution storage inst = institutions[msg.sender];
        
        RiskFlag memory flag = RiskFlag({
            loanHash: loanHash,
            riskLevel: riskLevel,
            reason: reason,
            flaggedBy: msg.sender,
            institutionName: inst.name,
            timestamp: block.timestamp
        });
        
        // Add to history
        if (loanRiskHistory[loanHash].length == 0) {
            flaggedLoans.push(loanHash);
        }
        loanRiskHistory[loanHash].push(flag);
        
        // Update current risk level (highest wins)
        if (uint8(riskLevel) > uint8(currentRiskLevel[loanHash])) {
            currentRiskLevel[loanHash] = riskLevel;
        }
        
        inst.flagCount++;
        totalFlags++;
        
        emit LoanRiskFlagged(loanHash, riskLevel, reason, msg.sender, block.timestamp);
    }
    
    // ============ Audit Logging ============
    
    /**
     * @notice Log an audit result
     */
    function logAudit(
        bytes32 auditHash,
        string memory summary,
        uint256 loansAnalyzed,
        uint256 criticalCount,
        uint256 highRiskCount
    ) external onlyRegistered {
        require(auditHash != bytes32(0), "Invalid hash");
        require(audits[auditHash].timestamp == 0, "Audit exists");
        require(bytes(summary).length <= 500, "Summary too long");
        
        audits[auditHash] = AuditRecord({
            auditHash: auditHash,
            summary: summary,
            auditor: msg.sender,
            timestamp: block.timestamp,
            loansAnalyzed: loansAnalyzed,
            criticalCount: criticalCount,
            highRiskCount: highRiskCount
        });
        
        auditHashes.push(auditHash);
        totalAudits++;
        
        emit AuditLogged(
            auditHash, 
            summary, 
            msg.sender, 
            loansAnalyzed, 
            criticalCount, 
            block.timestamp
        );
    }
    
    // ============ View Functions ============
    
    function getLoanRiskHistory(bytes32 loanHash) 
        external 
        view 
        returns (RiskFlag[] memory) 
    {
        return loanRiskHistory[loanHash];
    }
    
    function getLoanCurrentRisk(bytes32 loanHash) 
        external 
        view 
        returns (RiskLevel) 
    {
        return currentRiskLevel[loanHash];
    }
    
    function getInstitution(address addr) 
        external 
        view 
        returns (Institution memory) 
    {
        return institutions[addr];
    }
    
    function getRecentFlags(uint256 count) 
        external 
        view 
        returns (RiskFlag[] memory) 
    {
        uint256 total = flaggedLoans.length;
        uint256 returnCount = count > total ? total : count;
        RiskFlag[] memory recent = new RiskFlag[](returnCount);
        
        for (uint256 i = 0; i < returnCount; i++) {
            bytes32 loanHash = flaggedLoans[total - 1 - i];
            RiskFlag[] memory history = loanRiskHistory[loanHash];
            if (history.length > 0) {
                recent[i] = history[history.length - 1];
            }
        }
        
        return recent;
    }
    
    function getStats() 
        external 
        view 
        returns (
            uint256 _institutionCount,
            uint256 _totalFlags,
            uint256 _totalAudits,
            uint256 _uniqueLoans
        ) 
    {
        return (institutionCount, totalFlags, totalAudits, flaggedLoans.length);
    }
    
    function getAllInstitutions() 
        external 
        view 
        returns (Institution[] memory) 
    {
        Institution[] memory all = new Institution[](institutionCount);
        for (uint256 i = 0; i < institutionCount; i++) {
            all[i] = institutions[institutionAddresses[i]];
        }
        return all;
    }
}
