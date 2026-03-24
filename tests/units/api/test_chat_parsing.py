import unittest
from datetime import datetime
from zoneinfo import ZoneInfo
from unittest.mock import patch

from app.services import chat as chat_routes


class TestChatParsing(unittest.TestCase):
    def test_normalize_placa_variations(self) -> None:
        self.assertEqual(chat_routes._normalize_placa(" abc - 1234 "), "ABC-1234")
        self.assertEqual(chat_routes._normalize_placa("ABC1234"), "ABC-1234")
        self.assertEqual(chat_routes._normalize_placa("ABC 1234"), "ABC-1234")
        self.assertEqual(chat_routes._normalize_placa("abc-1234"), "ABC-1234")

    def test_parse_vehicle_filter_accepts_veiculo_id(self) -> None:
        user_input = "quais as minhas rotas de hoje veiculo 1"
        lowered = user_input.lower()
        veiculo_ids, placa = chat_routes._parse_vehicle_filter_from_text(user_input, lowered)
        self.assertEqual(veiculo_ids, [1])
        self.assertIsNone(placa)

    def test_parse_vehicle_filter_accepts_id_prefix(self) -> None:
        user_input = "quais as minhas rotas de ontem id 1"
        lowered = user_input.lower()
        veiculo_ids, placa = chat_routes._parse_vehicle_filter_from_text(user_input, lowered)
        self.assertEqual(veiculo_ids, [1])
        self.assertIsNone(placa)

    def test_parse_vehicle_filter_accepts_plate_variations(self) -> None:
        user_input = "quais as minhas rotas de ontem placa ABC 1234"
        lowered = user_input.lower()
        veiculo_ids, placa = chat_routes._parse_vehicle_filter_from_text(user_input, lowered)
        self.assertEqual(veiculo_ids, [])
        self.assertEqual(placa, "ABC-1234")

        user_input2 = "quais as minhas rotas de ontem placa ABC1234"
        lowered2 = user_input2.lower()
        veiculo_ids2, placa2 = chat_routes._parse_vehicle_filter_from_text(user_input2, lowered2)
        self.assertEqual(veiculo_ids2, [])
        self.assertEqual(placa2, "ABC-1234")

    def test_is_routes_query_request(self) -> None:
        self.assertTrue(chat_routes._is_routes_query_request("quais as minhas rotas de hoje"))
        self.assertFalse(chat_routes._is_routes_query_request("me manda um relatorio"))

    def test_should_direct_to_ui_not_entregas_false_positive(self) -> None:
        # Antes: substring "ga" casava com "entreg**as**" e mandava para a UI de otimização.
        self.assertFalse(chat_routes._should_direct_to_ui("lista de entregas de hoje"))
        self.assertFalse(
            chat_routes._should_direct_to_ui(
                "me manda um relatório de todas as entregas registradas"
            )
        )

    def test_should_direct_to_ui_ga_rodar_word_boundary(self) -> None:
        self.assertTrue(chat_routes._should_direct_to_ui("usa o ga pra otimizar"))
        self.assertTrue(chat_routes._should_direct_to_ui("quero rodar o algoritmo"))

    def test_heuristic_relatorio_entregas(self) -> None:
        h = chat_routes._heuristic_relatorio_args(
            "Me manda um relatório de todas as entregas registradas"
        )
        self.assertIsNotNone(h)
        assert h is not None
        self.assertEqual(h["intent"], "programacao_entregas")
        self.assertEqual(h["periodo"], "ultimos_12_meses")

    def test_heuristic_lista_medicamentos(self) -> None:
        h = chat_routes._heuristic_lista_medicamentos_args("Me manda a listagem dos medicamentos")
        self.assertIsNotNone(h)
        assert h is not None
        self.assertEqual(h["intent"], "lista_medicamentos")

    def test_heuristic_lista_medicamentos_respeita_relatorio(self) -> None:
        self.assertIsNone(
            chat_routes._heuristic_lista_medicamentos_args("Relatório por medicamento da semana")
        )

    def test_heuristic_lista_medicamentos_respeita_rotas(self) -> None:
        self.assertIsNone(
            chat_routes._heuristic_lista_medicamentos_args("Quais medicamentos na rota de hoje")
        )

    def test_infer_campos_lista_medicamentos(self) -> None:
        self.assertEqual(
            chat_routes._infer_campos_lista_medicamentos("lista com peso e volume"),
            ["peso", "volume"],
        )
        self.assertEqual(
            chat_routes._infer_campos_lista_medicamentos("medicamentos com prioridade"),
            ["prioridade"],
        )

    def test_heuristic_lista_medicamentos_com_campos(self) -> None:
        h = chat_routes._heuristic_lista_medicamentos_args(
            "Listagem dos medicamentos com peso e prioridade"
        )
        self.assertIsNotNone(h)
        assert h is not None
        self.assertEqual(h["intent"], "lista_medicamentos")
        self.assertEqual(h.get("lista_medicamentos_campos"), ["prioridade", "peso"])

    @patch.object(chat_routes, "_sao_paulo_now")
    def test_parse_routes_period_today_tomorrow_nextweek(self, mock_now) -> None:
        fixed = datetime(2026, 3, 18, 12, 0, 0, tzinfo=ZoneInfo("America/Sao_Paulo"))
        mock_now.return_value = fixed

        p_today = chat_routes._parse_routes_period("quais as rotas de hoje")
        self.assertIn("Hoje", p_today.label)

        p_tomorrow = chat_routes._parse_routes_period("quais as rotas de amanhã")
        self.assertIn("Amanhã", p_tomorrow.label)

        p_next_week = chat_routes._parse_routes_period("quais as rotas da semana que vem")
        self.assertIn("Semana que vem", p_next_week.label)
        # Com a data fixa 18/03/2026, a semana que vem (Seg-Dom) cai em 23/03 a 29/03.
        self.assertIn("23/03", p_next_week.label)
        self.assertIn("29/03", p_next_week.label)


if __name__ == "__main__":
    unittest.main()

