from app.parser import parse_itinerary_text


def test_parse_three_legs_with_then_separator() -> None:
    text = (
        "I want to fly from Nagpur to Delhi on the 18th of Feb, "
        "then from Amritsar to Jaipur on the 20th of Feb, "
        "then from Jaipur to Nagpur on the 22nd of Feb"
    )

    legs = parse_itinerary_text(text=text, year=2026)

    assert len(legs) == 3
    assert legs[0].origin_iata == "NAG"
    assert legs[0].destination_iata == "DEL"
    assert legs[1].origin_iata == "ATQ"
    assert legs[1].destination_iata == "JAI"
    assert legs[2].origin_iata == "JAI"
    assert legs[2].destination_iata == "NAG"


def test_parse_raises_for_invalid_text() -> None:
    bad_text = "Book the cheapest options you can find"

    try:
        parse_itinerary_text(text=bad_text, year=2026)
    except ValueError:
        assert True
        return

    assert False, "Expected ValueError for non-itinerary text"
