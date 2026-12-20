from divimart.openapi import CONTRACT, render


def test_the_committed_contract_matches_the_code() -> None:
    assert CONTRACT.read_text(encoding="utf-8") == render(), "run `make api-client`"
