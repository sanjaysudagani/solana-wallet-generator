#!/usr/bin/env python3
"""Generate Solana wallets with 24-word seed phrases and export to .xlsx."""

from __future__ import annotations

import argparse
import json
import os
from datetime import datetime, timezone

import base58
import xlsxwriter
from bip_utils import (
    Bip39MnemonicGenerator,
    Bip39SeedGenerator,
    Bip39WordsNum,
    Bip44,
    Bip44Changes,
    Bip44Coins,
)
from nacl.signing import SigningKey

MAX_WALLETS = 1_000_000
PROGRESS_INTERVAL = 1_000


def parse_wallet_count(value: str) -> int:
    normalized = str(value).replace(",", "").strip()
    try:
        count = int(normalized)
    except ValueError as exc:
        raise ValueError("Enter a positive whole number like 10, 100, 1000.") from exc

    if count <= 0:
        raise ValueError("Enter a positive whole number like 10, 100, 1000.")
    if count > MAX_WALLETS:
        raise ValueError(f"Enter {MAX_WALLETS:,} or less.")
    return count


def ask_wallet_count() -> int:
    while True:
        answer = input("How many Solana wallets do you need? (e.g. 10, 100, 1000, 100000): ")
        try:
            return parse_wallet_count(answer)
        except ValueError as err:
            print(f"Invalid input: {err}\n")


def default_output_name() -> str:
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
    return f"solana-wallets-{stamp}.xlsx"


def resolve_output_path(path_value: str | None) -> str:
    if not path_value:
        return os.path.abspath(default_output_name())

    path_value = path_value.strip()
    if not path_value:
        raise ValueError("Output path cannot be empty.")
    if not path_value.lower().endswith(".xlsx"):
        raise ValueError("Output file must end with .xlsx")
    return os.path.abspath(path_value)


def ensure_output_dir_exists(output_path: str) -> None:
    folder = os.path.dirname(output_path)
    if folder:
        os.makedirs(folder, exist_ok=True)


def generate_wallet_row(index: int) -> list[object]:
    mnemonic_obj = Bip39MnemonicGenerator().FromWordsNumber(Bip39WordsNum.WORDS_NUM_24)
    mnemonic = str(mnemonic_obj)

    seed_bytes = Bip39SeedGenerator(mnemonic).Generate()
    bip44_ctx = Bip44.FromSeed(seed_bytes, Bip44Coins.SOLANA)
    derived = (
        bip44_ctx.Purpose()
        .Coin()
        .Account(0)
        .Change(Bip44Changes.CHAIN_EXT)
        .AddressIndex(0)
    )
    private_key_32 = derived.PrivateKey().Raw().ToBytes()

    signing_key = SigningKey(private_key_32)
    public_key_32 = signing_key.verify_key.encode()
    secret_key_64 = private_key_32 + public_key_32

    base58_private_key = base58.b58encode(secret_key_64).decode("utf-8")
    numeric_private_key = json.dumps(list(secret_key_64))
    wallet_address = base58.b58encode(public_key_32).decode("utf-8")

    return [
        index,
        base58_private_key,
        numeric_private_key,
        wallet_address,
        mnemonic,
    ]


def write_xlsx(wallet_count: int, output_path: str) -> None:
    workbook = xlsxwriter.Workbook(output_path, {"constant_memory": True})
    worksheet = workbook.add_worksheet("Solana Wallets")

    # No colors in header as requested.
    header_fmt = workbook.add_format(
        {
            "bold": True,
            "align": "center",
            "valign": "vcenter",
            "border": 1,
        }
    )
    center_fmt = workbook.add_format({"align": "center", "valign": "vcenter", "border": 1})
    left_fmt = workbook.add_format({"align": "left", "valign": "vcenter", "border": 1})
    wrap_left_fmt = workbook.add_format(
        {"align": "left", "valign": "vcenter", "text_wrap": True, "border": 1}
    )

    worksheet.set_default_row(20)
    worksheet.set_row(0, 24)
    worksheet.freeze_panes(1, 0)
    worksheet.autofilter(0, 0, 0, 4)
    worksheet.set_column("A:A", 8)
    worksheet.set_column("B:B", 96)
    worksheet.set_column("C:C", 188)
    worksheet.set_column("D:D", 56)
    worksheet.set_column("E:E", 120)

    headers = [
        "S.No",
        "Base58 Private Key",
        "Numeric Private Key",
        "Wallet Address",
        "Seed Phrase (24 words)",
    ]
    for col, value in enumerate(headers):
        worksheet.write(0, col, value, header_fmt)

    for i in range(1, wallet_count + 1):
        row = generate_wallet_row(i)
        excel_row = i
        worksheet.write(excel_row, 0, row[0], center_fmt)
        worksheet.write(excel_row, 1, row[1], left_fmt)
        worksheet.write(excel_row, 2, row[2], wrap_left_fmt)
        worksheet.write(excel_row, 3, row[3], left_fmt)
        worksheet.write(excel_row, 4, row[4], wrap_left_fmt)

        if i % PROGRESS_INTERVAL == 0 or i == wallet_count:
            print(f"Generated {i:,} / {wallet_count:,} wallets...")

    workbook.close()


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Generate Solana wallets with 24-word seed phrases and export to .xlsx"
    )
    parser.add_argument("-c", "--count", help="Number of wallets to generate")
    parser.add_argument("-o", "--output", help="Output .xlsx path")
    return parser.parse_args()


def main() -> None:
    args = parse_args()

    print("Solana Wallet Generator (24-word seed phrase)")
    print("---------------------------------------------")

    count = parse_wallet_count(args.count) if args.count is not None else ask_wallet_count()
    output_path = resolve_output_path(args.output)
    ensure_output_dir_exists(output_path)

    print(f"\nGenerating {count:,} wallet(s)...")
    print(f"Output file: {output_path}\n")

    write_xlsx(count, output_path)

    print("\nDone.")
    print(f"Excel file created at: {output_path}")
    print("Keep this file private. It contains private keys and seed phrases.")


if __name__ == "__main__":
    main()
