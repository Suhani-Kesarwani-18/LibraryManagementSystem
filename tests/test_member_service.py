"""Member rules: validation, uniqueness (service AND database level), deactivation."""
import pytest
from sqlalchemy.exc import IntegrityError

from models import Member
from validators.errors import BusinessRuleError, DuplicateError, ValidationError


def test_register_valid_member_standardizes_data(ctx):
    m = ctx.members.register_member("mem-00005", "  Ravi   Kumar ", "Ravi.Kumar@Example.com", "+91 98123-45678", "student")
    assert (m["member_code"], m["full_name"], m["email"], m["phone"], m["member_type"]) == (
        "MEM-00005", "Ravi Kumar", "ravi.kumar@example.com", "9812345678", "Student")


def test_next_member_code_follows_existing(ctx, member):
    assert ctx.members.next_member_code() == "MEM-00002"


@pytest.mark.parametrize("field,value", [("email", "not-an-email"), ("phone", "12345"), ("full_name", "  "),
                                         ("member_type", "Alien"), ("member_code", "M-1")])
def test_invalid_member_fields_rejected(ctx, field, value):
    data = dict(member_code="MEM-00001", full_name="Asha Rawat", email="a@b.com", phone="9876543210", member_type="Student")
    data[field] = value
    with pytest.raises(ValidationError) as exc:
        ctx.members.register_member(**data)
    assert field in exc.value.errors
    assert ctx.search.search_members("") == []


def test_duplicate_member_id_email_and_phone_are_prevented(ctx, member):
    with pytest.raises(DuplicateError):   # same ID
        ctx.members.register_member("MEM-00001", "Other Person", "other@example.com", "9111111111", "Student")
    with pytest.raises(DuplicateError):   # same email, different case
        ctx.members.register_member("MEM-00002", "Other Person", "ASHA@example.com", "9111111111", "Student")
    with pytest.raises(DuplicateError):   # same phone typed differently
        ctx.members.register_member("MEM-00002", "Other Person", "other@example.com", "+91-98765 43210", "Student")
    assert len(ctx.search.search_members("")) == 1
    assert ctx.quality.prevented_summary()["duplicates_prevented"] == 3


def test_same_name_needs_confirmation(ctx, member):
    with pytest.raises(DuplicateError) as exc:
        ctx.members.register_member("MEM-00002", "asha rawat", "x@example.com", "9111111111", "Student")
    assert exc.value.field == "full_name"
    assert ctx.members.register_member("MEM-00002", "asha rawat", "x@example.com", "9111111111", "Student",
                                       confirmed_not_duplicate=True)["member_code"] == "MEM-00002"


def test_database_rejects_duplicate_member_code_if_service_is_bypassed(ctx, member):
    with pytest.raises(IntegrityError):
        with ctx.db.session_scope() as session:
            session.add(Member(member_code="MEM-00001", full_name="Z Z", name_norm="z z", email="z@z.com",
                               phone="9000000000", member_type="Student"))


def test_find_duplicates_by_email_phone_and_name(ctx, member):
    found = ctx.members.find_duplicates(email="asha@example.com", phone="98765 43210", full_name="Asha Rawat")
    assert len(found) == 1                                     # one member, several reasons combined
    reason = found[0].reason.lower()
    assert "same email" in reason and "same phone number" in reason and "same name" in reason


def test_update_member_cannot_take_anothers_email(ctx, member):
    other = ctx.members.register_member("MEM-00002", "Ravi Kumar", "ravi@example.com", "9812345678", "Student")
    with pytest.raises(DuplicateError):
        ctx.members.update_member(other["id"], "Ravi Kumar", "asha@example.com", "9812345678", "Student", "ACTIVE")


def test_deactivate_member_keeps_history_and_blocks_new_loans(ctx, book, member):
    ctx.circulation.issue_book("BK-00001-C01", "MEM-00001")
    with pytest.raises(BusinessRuleError):                      # still holds a book
        ctx.members.deactivate_member(member["id"])
    ctx.circulation.return_book("BK-00001-C01")
    assert ctx.members.deactivate_member(member["id"])["status"] == "INACTIVE"
    assert len(ctx.circulation.history()) == 1                   # history preserved
    with pytest.raises(BusinessRuleError):
        ctx.circulation.issue_book("BK-00001-C02", "MEM-00001")
