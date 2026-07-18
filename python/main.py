from bitcoinrpc.authproxy import AuthServiceProxy ,JSONRPCException
from decimal import Decimal
import os


def ensure_wallet(client, name):
    try:
        client.createwallet(name)
    except JSONRPCException:
        try:
            client.loadwallet(name)
        except JSONRPCException:
            pass


def main():
    try:
        # Connect to Bitcoin Core RPC
        rpc_user = "alice"
        rpc_password = "password"
        rpc_host = "127.0.0.1"
        rpc_port = 18443

        base_rpc_url = f"http://{rpc_user}:{rpc_password}@{rpc_host}:{rpc_port}"

        # General RPC client
        client = AuthServiceProxy(base_rpc_url)

        blockchain_info = client.getblockchaininfo()
        print("Blockchain Info:", blockchain_info)

        # Create / Load wallets
        ensure_wallet(client, "Miner")
        ensure_wallet(client, "Alice")

        miner = AuthServiceProxy(f"{base_rpc_url}/wallet/Miner")
        alice = AuthServiceProxy(f"{base_rpc_url}/wallet/Alice")

        # Fund Miner
        miner_addr = miner.getnewaddress()
        client.generatetoaddress(101, miner_addr)

        print("Miner balance:", miner.getbalance())

        # Fund Alice
        alice_addr = alice.getnewaddress()

        miner.sendtoaddress(alice_addr, Decimal("20"))
        client.generatetoaddress(1, miner_addr)

        print("Alice balance:", alice.getbalance())

        assert alice.getbalance() > 0

        # Build refund transaction
        utxos = alice.listunspent()
        utxo = utxos[0]

        tx_input = [{
            "txid": utxo["txid"],
            "vout": utxo["vout"],
            "sequence": 10
        }]

        miner_return = miner.getnewaddress()
        change_addr = alice.getnewaddress()

        tx_outputs = [
            {miner_return: Decimal("10")},
            {change_addr: Decimal("9.9999")}
        ]

        raw = alice.createrawtransaction(tx_input, tx_outputs)

        # Verify version + sequence
        decoded = client.decoderawtransaction(raw)

        print(
            "Version:",
            decoded["version"],
            "Sequence:",
            decoded["vin"][0]["sequence"]
        )

        # Sign transaction
        signed = alice.signrawtransactionwithwallet(raw)["hex"]

        # Attempt early broadcast
        try:
            client.sendrawtransaction(signed)
            print("Unexpected: broadcast succeeded.")
        except JSONRPCException as e:
            print("Expected early broadcast failure:", e)

        # Mine 10 more blocks
        client.generatetoaddress(10, miner_addr)

        # Broadcast again
        refund_txid = client.sendrawtransaction(signed)

        print("Refund TXID:", refund_txid)

        client.generatetoaddress(1, miner_addr)

        print("Alice balance:", alice.getbalance())

        # Write output
        out_path = os.path.join(
            os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
            "out.txt"
        )

        with open(out_path, "w") as f:
            f.write(f"{refund_txid}\n")

    except JSONRPCException as e:
        print("RPC error:", e)


if __name__ == "__main__":
    main()
