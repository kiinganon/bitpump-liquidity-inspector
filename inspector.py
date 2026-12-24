import json
import urllib.request

url = "https://base-rpc.publicnode.com"

def rpc(method, params):
    if method not in ("eth_chainId", "eth_blockNumber", "eth_call"):
        raise ValueError("READ ONLY MODE")
    data = json.dumps({
        "jsonrpc": "2.0",
        "method": method,
        "params": params,
        "id": 1
    }).encode()
    req = urllib.request.Request(
        url, data=data,
        headers={"Content-Type": "application/json", "User-Agent": "Mozilla/5.0"}
    )
    with urllib.request.urlopen(req, timeout=30) as r:
        result = json.load(r)
    if "error" in result:
        raise RuntimeError(result["error"])
    return result["result"]

chain = int(rpc("eth_chainId", []), 16)
if chain != 8453:
    raise SystemExit("Wrong network: Base required")
print("BitPump Liquidity Inspector V1")
print("Chain ID:", chain)
print("Block:", int(rpc("eth_blockNumber", []), 16))
print("READ ONLY MODE ACTIVE")

import os
import time

NPM = "0x03a520b32C04BF3bEEf7BEb72E919cf822Ed34f1"

import os
import re

WALLET = os.environ.get("INSPECTOR_WALLET", "").lower()

if not re.fullmatch(r"0x[0-9a-f]{40}", WALLET):
    raise SystemExit("Set a valid INSPECTOR_WALLET address.")


POSITIONS = [
    int(x.strip())
    for x in os.environ.get(
        "INSPECTOR_POSITIONS", ""
    ).split(",")
    if x.strip()
]

WETH = "0x4200000000000000000000000000000000000006"
USDC = "0x833589fcd6edb6e08f4c7c32d4f71b54bda02913"
CUNT = "0xdcff3a32b0ee411ba73bc90e55f50da8fb6f3c34"

ASSETS = {
    WETH.lower(): "WETH",
    USDC.lower(): "USDC",
    CUNT.lower(): "CUNT"
}

block = rpc("eth_blockNumber", [])

def read_position(selector, token_id):
    return rpc("eth_call", [{
        "to": NPM,
        "data": selector + format(token_id, "064x")
    }, block])

def inspect(token_id):
    raw = read_position("0x99fbab88", token_id)[2:]
    w = [
        int(raw[i:i+64], 16)
        for i in range(0, len(raw), 64)
    ]

    if len(w) != 12:
        raise ValueError("Invalid position response")

    owner = read_position("0x6352211e", token_id)
    t0 = "0x" + format(w[2], "040x")
    t1 = "0x" + format(w[3], "040x")

    return {
        "position_id": token_id,
        "owner": "0x" + owner[-40:],
        "token0": t0,
        "token1": t1,
        "asset0": ASSETS.get(t0, "UNVERIFIED"),
        "asset1": ASSETS.get(t1, "UNVERIFIED"),
        "fee_percent": w[4] / 10000,
        "liquidity": str(w[7]),
        "has_position_liquidity": w[7] > 0,
        "owed0_raw": str(w[10]),
        "owed1_raw": str(w[11])
    }


if not POSITIONS:
    count = int(rpc("eth_call", [{
        "to": NPM,
        "data": "0x70a08231" + WALLET[2:].zfill(64)
    }, block]), 16)

    for index in range(count):
        raw = rpc("eth_call", [{
            "to": NPM,
            "data": "0x2f745c59"
            + WALLET[2:].zfill(64)
            + format(index, "064x")
        }, block])

        POSITIONS.append(int(raw, 16))

    print("Automatically discovered:", POSITIONS)

report = []

print("\nSCANNING NFT POSITIONS\n")

for token_id in POSITIONS:
    try:
        result = inspect(token_id)
    except Exception as e:
        result = {
            "position_id": token_id,
            "error": str(e)
        }

    report.append(result)
    print(json.dumps(result, indent=2))
    time.sleep(1)

os.makedirs("reports", exist_ok=True)

with open("reports/positions.json", "w") as f:
    json.dump({
        "chain_id": 8453,
        "block": int(block, 16),
        "positions": report
    }, f, indent=2)

print("\nSCAN COMPLETE")
print("Saved: reports/positions.json")

print("\n=== READ ONLY RECOVERY SIMULATION ===")

import decimal

D = decimal.Decimal
decimal.getcontext().prec = 80


def encode(n):
    return format(n, "064x")

for p in report:
    if p.get("owner", "").lower() != WALLET:
        continue

    liquidity = int(p.get("liquidity", "0"))

    if liquidity == 0:
        continue

    token_id = p["position_id"]

    try:
        timestamp = rpc("eth_call", [{
            "to": NPM,
            "data": "0x99fbab88" + encode(token_id)
        }, block])

        data = "0x0c49ccbe" + "".join([
            encode(token_id),
            encode(liquidity),
            encode(0),
            encode(0),
            encode(2**256 - 1)
        ])

        result = rpc("eth_call", [{
            "from": WALLET,
            "to": NPM,
            "data": data
        }, block])[2:]

        amount0 = int(result[:64], 16)
        amount1 = int(result[64:128], 16)

        print("\nPosition:", token_id)
        print("Simulation: SUCCESS")
        print("Token0 raw:", amount0)
        print("Token1 raw:", amount1)

        for i, amount in enumerate([amount0, amount1]):
            asset = p.get("asset" + str(i))

            if asset == "WETH":
                print("WETH principal:", D(amount) / D(10**18))

            elif asset == "USDC":
                print("USDC principal:", D(amount) / D(10**6))

        print("NO TRANSACTION EXECUTED")

    except Exception as e:
        print("Simulation failed:", str(e))

print("\nRECOVERY SIMULATION COMPLETE")

print("\n=== ATOMIC COLLECTION SIMULATION ===")

token_id = int(os.environ.get("INSPECTOR_ATOMIC_ID", "0"))

try:
    if token_id == 0:
        raise ValueError("No atomic position configured")
    if inspect(token_id)["owner"].lower() != WALLET:
        raise ValueError("Position not owned by configured wallet")
    raw = read_position("0x99fbab88", token_id)[2:]
    liquidity = int(raw[7*64:8*64], 16)

    decrease = "0c49ccbe" + "".join([
        encode(token_id),
        encode(liquidity),
        encode(0),
        encode(0),
        encode(2**256 - 1)
    ])

    collect = "fc6f7865" + "".join([
        encode(token_id),
        WALLET[2:].zfill(64),
        encode(2**128 - 1),
        encode(2**128 - 1)
    ])

    def dynamic_bytes(h):
        return encode(len(h)//2) + h.ljust(
            ((len(h)+63)//64)*64, "0"
        )

    a = dynamic_bytes(decrease)
    b = dynamic_bytes(collect)

    data = "0xac9650d8" + "".join([
        encode(32),
        encode(2),
        encode(64),
        encode(64 + len(a)//2),
        a,
        b
    ])

    result = rpc("eth_call", [{
        "from": WALLET,
        "to": NPM,
        "data": data
    }, block])[2:]

    def uint(offset):
        return int(result[offset*2:offset*2+64], 16)

    base = uint(0) + 32
    offset = base + uint(base + 32)
    assert uint(offset) == 64

    amount0 = uint(offset + 32)
    amount1 = uint(offset + 64)

    print("Position:", token_id)
    print("Atomic simulation: SUCCESS")
    print("Collectible token0 raw:", amount0)
    print("Token1 raw:", amount1)
    print("Gas paid: 0")
    print("NO TRANSACTION EXECUTED")

except Exception as e:
    print("Collection simulation failed:", str(e))

print("\n=== CUNTCOIIN POOL DISCOVERY ===")

FACTORY = "0x33128a8fc17869897dce68ed026d694621f6fdfd"

def contract_call(to, data):
    return rpc("eth_call", [{
        "to": to,
        "data": data
    }, block])

def address_word(address):
    return address[2:].lower().zfill(64)

pools = []

for asset, token, decimals in [
    ("WETH", WETH, 18),
    ("USDC", USDC, 6)
]:
    for fee in [100, 500, 3000, 10000]:
        try:
            data = "0x1698ee82" + "".join([
                address_word(CUNT),
                address_word(token),
                encode(fee)
            ])

            result = contract_call(FACTORY, data)
            pool = "0x" + result[-40:]

            if int(pool, 16) == 0:
                print(asset, fee, "NO POOL")
                continue

            reserve = int(contract_call(
                token,
                "0x70a08231" + address_word(pool)
            ), 16)

            cunt_balance = int(contract_call(
                CUNT,
                "0x70a08231" + address_word(pool)
            ), 16)

            active = int(contract_call(
                pool, "0x1a686502"
            ), 16)

            item = {
                "pool": pool,
                "pair": "CUNT/" + asset,
                "fee_percent": fee / 10000,
                "reserve_asset": asset,
                "reserve": str(D(reserve)/D(10**decimals)),
                "cunt_balance": str(D(cunt_balance)/D(10**18)),
                "active_liquidity": str(active),
                "has_positive_token_balance": reserve > 0
            }

            pools.append(item)
            print(json.dumps(item, indent=2))

        except Exception as e:
            print(asset, fee, "ERROR:", str(e))
            pools.append({
                "pair": "CUNT/" + asset,
                "fee": fee,
                "error": str(e)
            })

        time.sleep(1)

with open("reports/pools.json", "w") as f:
    json.dump({
        "chain_id": 8453,
        "block": int(block, 16),
        "pools": pools
    }, f, indent=2)

print("\nPOOL DISCOVERY COMPLETE")
print("Saved: reports/pools.json")
print("NO TRANSACTIONS EXECUTED")

print("\n=== AUTOMATIC WALLET NFT DISCOVERY ===")

count = int(contract_call(
    NPM,
    "0x70a08231" + address_word(WALLET)
), 16)

print("Total V3 NFTs owned:", count)

discovered = []

for index in range(count):
    try:
        raw = contract_call(
            NPM,
            "0x2f745c59" +
            address_word(WALLET) +
            encode(index)
        )

        nft_id = int(raw, 16)
        item = inspect(nft_id)
        discovered.append(item)

        print(json.dumps(item, indent=2))
        time.sleep(1)

    except Exception as e:
        print("Discovery error:", str(e))

with open("reports/wallet_nfts.json", "w") as f:
    json.dump({
        "chain_id": 8453,
        "block": int(block, 16),
        "wallet": WALLET,
        "total_owned": count,
        "positions": discovered
    }, f, indent=2)

print("\nWALLET NFT DISCOVERY COMPLETE")
print("NO TRANSACTIONS EXECUTED")

print("\n=== UNISWAP V4 WALLET DISCOVERY ===")

V4_PM = "0x7c5f5a4bbd8fd63184577525326123b519429bdc"

try:
    count_v4 = int(contract_call(
        V4_PM,
        "0x70a08231" + address_word(WALLET)
    ), 16)

    print("V4 Position Manager:", V4_PM)
    print("V4 NFTs owned:", count_v4)

    with open("reports/v4_summary.json", "w") as f:
        json.dump({
            "chain_id": 8453,
            "block": int(block, 16),
            "wallet": WALLET,
            "position_manager": V4_PM,
            "total_owned": count_v4
        }, f, indent=2)

    print("Saved: reports/v4_summary.json")

except Exception as e:
    print("V4 discovery error:", str(e))

print("NO TRANSACTIONS EXECUTED")
