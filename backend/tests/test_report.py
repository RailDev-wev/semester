from semester.engine.player import Player
from semester.report import category_name, money_by_category, semester_report


def test_money_split_and_names():
    ledger = [{"week": 1, "category": "rent", "amount": -100},
              {"week": 1, "category": "allowance", "amount": 300},
              {"week": 2, "category": "rent", "amount": -100}]
    spent, earned = money_by_category(ledger)
    assert spent == {"rent": 200} and earned == {"allowance": 300}
    assert category_name("event_weird_tag") == "Other: weird tag"


def test_report_for_new_player_is_balanced():
    report = semester_report(Player("x", "Test"))
    assert report["insights"] == ["A balanced semester. You'd make a good senior."]
