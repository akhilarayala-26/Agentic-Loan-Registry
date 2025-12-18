// SPDX-License-Identifier: MIT
pragma solidity ^0.8.19;

/**
 * @title AuditRegistry
 * @notice Smart contract for logging audit results on Avalanche Fuji testnet
 * @dev Stores audit hashes with timestamps and summaries for proof-of-work verification
 */
contract AuditRegistry {
    
    struct AuditRecord {
        bytes32 auditHash;
        string summary;
        address auditor;
        uint256 timestamp;
        bool exists;
    }
    
    // Mapping from audit hash to audit record
    mapping(bytes32 => AuditRecord) public audits;
    
    // Array of all audit hashes for enumeration
    bytes32[] public auditHashes;
    
    // Owner of the contract
    address public owner;
    
    // Events
    event AuditLogged(
        bytes32 indexed auditHash,
        string summary,
        address indexed auditor,
        uint256 timestamp
    );
    
    event OwnershipTransferred(
        address indexed previousOwner,
        address indexed newOwner
    );
    
    // Modifiers
    modifier onlyOwner() {
        require(msg.sender == owner, "AuditRegistry: caller is not the owner");
        _;
    }
    
    constructor() {
        owner = msg.sender;
        emit OwnershipTransferred(address(0), msg.sender);
    }
    
    /**
     * @notice Log an audit result on-chain
     * @param auditHash The SHA256 hash of the audit data
     * @param summary A brief summary of the audit findings
     */
    function logAudit(bytes32 auditHash, string memory summary) external {
        require(auditHash != bytes32(0), "AuditRegistry: invalid audit hash");
        require(!audits[auditHash].exists, "AuditRegistry: audit already exists");
        require(bytes(summary).length > 0, "AuditRegistry: summary cannot be empty");
        require(bytes(summary).length <= 500, "AuditRegistry: summary too long");
        
        AuditRecord memory record = AuditRecord({
            auditHash: auditHash,
            summary: summary,
            auditor: msg.sender,
            timestamp: block.timestamp,
            exists: true
        });
        
        audits[auditHash] = record;
        auditHashes.push(auditHash);
        
        emit AuditLogged(auditHash, summary, msg.sender, block.timestamp);
    }
    
    /**
     * @notice Retrieve an audit record by its hash
     * @param auditHash The hash of the audit to retrieve
     * @return summary The audit summary
     * @return auditor The address that logged the audit
     * @return timestamp When the audit was logged
     */
    function getAudit(bytes32 auditHash) external view returns (
        string memory summary,
        address auditor,
        uint256 timestamp
    ) {
        require(audits[auditHash].exists, "AuditRegistry: audit not found");
        AuditRecord memory record = audits[auditHash];
        return (record.summary, record.auditor, record.timestamp);
    }
    
    /**
     * @notice Check if an audit exists
     * @param auditHash The hash to check
     * @return exists Whether the audit exists
     */
    function auditExists(bytes32 auditHash) external view returns (bool) {
        return audits[auditHash].exists;
    }
    
    /**
     * @notice Get the total number of audits logged
     * @return count The number of audits
     */
    function getAuditCount() external view returns (uint256) {
        return auditHashes.length;
    }
    
    /**
     * @notice Get audit hash by index
     * @param index The index in the auditHashes array
     * @return auditHash The audit hash at that index
     */
    function getAuditHashByIndex(uint256 index) external view returns (bytes32) {
        require(index < auditHashes.length, "AuditRegistry: index out of bounds");
        return auditHashes[index];
    }
    
    /**
     * @notice Transfer ownership of the contract
     * @param newOwner The address of the new owner
     */
    function transferOwnership(address newOwner) external onlyOwner {
        require(newOwner != address(0), "AuditRegistry: new owner is the zero address");
        emit OwnershipTransferred(owner, newOwner);
        owner = newOwner;
    }
}
