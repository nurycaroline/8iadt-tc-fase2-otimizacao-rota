import pytest
from unittest.mock import patch, mock_open

from app.ga.deliveries import get_deliveries_from_csv


def test_get_deliveries_from_csv_success():
    """Verifica se a leitura de um CSV válido retorna a lista de tuplas correta."""
    # Simulamos o conteúdo de um arquivo CSV
    csv_content = (
        "latitude,longitude,prioridade,cidade\n"
        "-23.5505,-46.6333,1,sao_paulo\n"
        "-23.5611,-46.6559,2,florianopolis\n"
    )

    # Fazemos o patch da função 'open' nativa para retornar nosso conteúdo simulado
    with patch("builtins.open", mock_open(read_data=csv_content)):
        deliveries = get_deliveries_from_csv("dummy_path.csv")

        assert len(deliveries) == 2
        # Verifica o primeiro item: (lat, lon, priority, city)
        assert deliveries[0] == (-23.5505, -46.6333, 1, "sao_paulo")
        # Verifica tipos de dados
        assert isinstance(deliveries[0][0], float)
        assert isinstance(deliveries[0][2], int)


def test_get_deliveries_from_csv_empty():
    """Verifica o comportamento com um arquivo que tem apenas o cabeçalho."""
    csv_content = "latitude,longitude,prioridade\n"

    with patch("builtins.open", mock_open(read_data=csv_content)):
        deliveries = get_deliveries_from_csv("empty.csv")
        assert deliveries == []


def test_get_deliveries_from_csv_missing_column():
    """Garante que o código levanta um erro se o cabeçalho estiver errado."""
    # Falta a coluna 'prioridade'
    csv_content = "latitude,longitude\n-23.5,-46.6\n"

    with patch("builtins.open", mock_open(read_data=csv_content)):
        with pytest.raises(KeyError, match="prioridade"):
            get_deliveries_from_csv("invalid_header.csv")


def test_get_deliveries_from_csv_invalid_data():
    """Verifica se o código quebra corretamente ao encontrar dados não numéricos."""
    # 'high' não pode ser convertido para float/int
    csv_content = "latitude,longitude,prioridade\n-23.5,-46.6,high\n"

    with patch("builtins.open", mock_open(read_data=csv_content)):
        with pytest.raises(ValueError):
            get_deliveries_from_csv("bad_data.csv")