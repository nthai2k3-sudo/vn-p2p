const fs = require("node:fs");
const path = require("node:path");
const base = path.resolve(__dirname, "..");
const output = path.resolve(base, "../server/static/demo-assets");
const contracts = Object.fromEntries(["MockVNDT", "P2PMicroLendingV3"].map(name => [
  name, require(path.join(base, "artifacts", "contracts", name + ".sol", name + ".json")).abi
]));
fs.mkdirSync(output, { recursive: true });
fs.copyFileSync(path.join(base, "node_modules/ethers/dist/ethers.umd.min.js"), path.join(output, "ethers.min.js"));
fs.writeFileSync(path.join(output, "contracts.json"), JSON.stringify(contracts));
