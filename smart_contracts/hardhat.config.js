require("@nomicfoundation/hardhat-ethers");

module.exports = { solidity: { version: "0.8.24", settings: { viaIR: true, optimizer: { enabled: true, runs: 200 } } } };
