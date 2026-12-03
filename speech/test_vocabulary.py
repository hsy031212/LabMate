import unittest

from .vocabulary import normalize_components


class ComponentNormalizationTests(unittest.TestCase):
    def test_keeps_week_quantities_and_action_words(self):
        self.assertEqual(
            normalize_components("14주차에 브레드 보드 3개는 반납하고 아주 이노 2개는 빌릴게."),
            "14주차에 브레드보드 3개는 반납하고 아두이노 2개는 빌릴게.",
        )

    def test_keeps_exclusion_and_particles(self):
        self.assertEqual(
            normalize_components("써보모터는 빼고 DC 모터만 내일 돌려줘."),
            "서보모터는 빼고 직류모터만 내일 돌려줘.",
        )

    def test_preserves_board_variants(self):
        self.assertEqual(
            normalize_components("ARDUINO Nano 33 BLE와 Arduino Uno를 확인해 줘."),
            "아두이노 나노 33 BLE와 아두이노 우노를 확인해 줘.",
        )

    def test_keeps_canonical_component_names_stable(self):
        text = "아두이노 우노와 아두이노 나노 33 BLE, LED, 저항, 직류모터, 조도센서"
        self.assertEqual(normalize_components(text), text)

    def test_leaves_ambiguous_and_embedded_words_alone(self):
        for text in ("써보면 다시 알려줘.", "초음파로 거리를 재줘.", "테스트breadboard가 있어."):
            with self.subTest(text=text):
                self.assertEqual(normalize_components(text), text)
