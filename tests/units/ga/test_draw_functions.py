import pytest
import pygame
from unittest.mock import MagicMock, patch

from scripts._draw_functions import draw_locations, draw_paths, draw_priority_bar, draw_controls_info


@pytest.fixture
def mock_screen():
    """Cria um mock para a superfície do Pygame."""
    return MagicMock(spec=pygame.Surface)


# --- Teste de Desenho de Localizações ---

def test_draw_locations_calls_pygame(mock_screen):
    """Verifica se a função draw_circle do pygame é chamada para cada localização."""
    locations = [(10, 10), (20, 20)]
    color = (255, 0, 0)
    radius = 5

    with patch('pygame.draw.circle') as mock_draw_circle:
        draw_locations(mock_screen, locations, color, radius)

        # Deve ser chamado 2 vezes (uma para cada localização)
        assert mock_draw_circle.call_count == 2
        # Verifica se o primeiro círculo foi desenhado na posição correta
        mock_draw_circle.assert_any_call(mock_screen, color, (10, 10), radius)


# --- Teste de Desenho de Caminhos ---

def test_draw_paths_calls_lines(mock_screen):
    """Verifica se a função draw_lines do pygame é chamada corretamente."""
    path = [(0, 0), (10, 10), (20, 0)]
    color = (0, 255, 0)

    with patch('pygame.draw.lines') as mock_draw_lines:
        draw_paths(mock_screen, path, color, width=2)

        # Verifica se chamou draw.lines com o caminho completo e o parâmetro 'closed=True'
        mock_draw_lines.assert_called_once_with(mock_screen, color, True, path, width=2)


# --- Teste da Barra de Prioridade ---

def test_draw_priority_bar_logic(mock_screen):
    """Verifica se a barra de prioridade desenha retângulos proporcionais."""
    path_locs = [(0.0, 0.0), (1.0, 1.0)]
    priority_map = {(0.0, 0.0): 1, (1.0, 1.0): 3}
    p_to_color = {1: (255, 0, 0), 3: (0, 0, 255)}

    with patch('pygame.draw.rect') as mock_draw_rect:
        draw_priority_bar(mock_screen, path_locs, priority_map, p_to_color, 0, 0, 100, 20)

        # Deve desenhar 2 retângulos (cada um com 50px de largura, pois 100/2 = 50)
        assert mock_draw_rect.call_count == 2
        # Verifica se o primeiro retângulo (prioridade 1 -> vermelho) foi desenhado
        # O Rect é (x, y, width, height)
        mock_draw_rect.assert_any_call(mock_screen, (255, 0, 0), (0, 0, 50, 20))


# --- Teste de Informações de Controle ---

def test_draw_controls_info_text_rendering(mock_screen):
    """Garante que as informações de controle tentam renderizar texto na tela."""
    with patch('pygame.font.SysFont') as mock_font:
        # Criamos um mock para o objeto de fonte que retorna um mock de superfície de texto
        mock_font_obj = MagicMock()
        mock_font.return_value = mock_font_obj

        draw_controls_info(mock_screen, paused=True, show_second_best=False)

        # Verifica se a fonte Arial foi solicitada
        mock_font.assert_called_with('Arial', 12)
        # Verifica se a tela recebeu o comando blit (desenhar a superfície de texto)
        assert mock_screen.blit.called


# --- Teste de Caso de Borda (Caminho Vazio) ---

def test_draw_paths_empty_does_nothing(mock_screen):
    """Garante que o código não quebra se passarmos uma rota vazia."""
    with patch('pygame.draw.lines') as mock_draw_lines:
        draw_paths(mock_screen, [], (0, 0, 0))
        assert not mock_draw_lines.called