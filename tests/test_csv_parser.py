import pytest
from app.services.csv_parser import parse_and_validate


def csv(content: str) -> bytes:
    return content.strip().encode("utf-8")


def test_valid_csv_with_phone():
    rows, result = parse_and_validate(csv("""
name,address,phone
General Hospital,123 Main St,555-1234
City Clinic,456 Oak Ave,555-5678
"""))
    assert result.valid is True
    assert len(rows) == 2
    assert rows[0].phone == "555-1234"


def test_valid_csv_without_phone():
    rows, result = parse_and_validate(csv("""
name,address,phone
General Hospital,123 Main St,
"""))
    assert result.valid is True
    assert rows[0].phone is None


def test_missing_name_column():
    _, result = parse_and_validate(csv("""
address,phone
123 Main St,555-1234
"""))
    assert result.valid is False
    assert any("name" in e for e in result.errors)


def test_missing_address_column():
    _, result = parse_and_validate(csv("""
name,phone
General Hospital,555-1234
"""))
    assert result.valid is False
    assert any("address" in e for e in result.errors)


def test_empty_file():
    _, result = parse_and_validate(b"")
    assert result.valid is False


def test_exceeds_max_rows():
    header = "name,address,phone\n"
    rows = "".join(f"Hospital {i},Address {i},\n" for i in range(21))
    _, result = parse_and_validate((header + rows).encode())
    assert result.valid is False
    assert any("20" in e for e in result.errors)


def test_exactly_max_rows():
    header = "name,address,phone\n"
    rows = "".join(f"Hospital {i},Address {i},\n" for i in range(20))
    parsed_rows, result = parse_and_validate((header + rows).encode())
    assert result.valid is True
    assert len(parsed_rows) == 20


def test_row_with_missing_name_skipped():
    rows, result = parse_and_validate(csv("""
name,address,phone
,123 Main St,555-1234
City Clinic,456 Oak Ave,
"""))
    # One row has error, one is valid
    assert len(rows) == 1
    assert result.valid is False
    assert any("Row 1" in e for e in result.errors)


def test_whitespace_stripped():
    rows, result = parse_and_validate(csv("""
name , address , phone
  General Hospital  ,  123 Main St  ,  555-1234  
"""))
    assert result.valid is True
    assert rows[0].name == "General Hospital"
    assert rows[0].address == "123 Main St"
    assert rows[0].phone == "555-1234"
