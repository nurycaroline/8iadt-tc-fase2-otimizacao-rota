import unittest

from fastapi import HTTPException

from app.api.routes.deliveries import _origin_for_city


class TestDeliveriesOriginCity(unittest.TestCase):
    def test_origin_for_city_returns_expected_coordinates(self) -> None:
        self.assertEqual(_origin_for_city("sao_paulo"), (-23.5505, -46.6333))
        self.assertEqual(_origin_for_city("florianopolis"), (-27.5949, -48.5482))
        self.assertEqual(_origin_for_city("blumenau"), (-26.9155, -49.0709))
        self.assertEqual(_origin_for_city("curitiba"), (-25.4290, -49.2671))

    def test_origin_for_city_normalizes_case_and_spaces(self) -> None:
        self.assertEqual(_origin_for_city("  Curitiba  "), (-25.4290, -49.2671))

    def test_origin_for_city_raises_on_invalid_city(self) -> None:
        with self.assertRaises(HTTPException) as ctx:
            _origin_for_city("porto_alegre")
        self.assertEqual(ctx.exception.status_code, 422)
