import unittest

from .vocabulary import normalize_components, normalize_transcript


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

    def test_handles_spacing_variants_of_observed_part_errors(self):
        self.assertEqual(
            normalize_components("아주이노를 빌리고 서보 모토는 반납해요."),
            "아두이노를 빌리고 서보모터는 반납해요.",
        )
        self.assertEqual(normalize_components("아주 이 노래를 좋아해."), "아주 이 노래를 좋아해.")

    def test_keeps_canonical_component_names_stable(self):
        text = "아두이노 우노와 아두이노 나노 33 BLE, LED, 저항, 직류모터, 조도센서"
        self.assertEqual(normalize_components(text), text)

    def test_leaves_ambiguous_and_embedded_words_alone(self):
        for text in ("써보면 다시 알려줘.", "초음파로 거리를 재줘.", "테스트breadboard가 있어."):
            with self.subTest(text=text):
                self.assertEqual(normalize_components(text), text)


class TranscriptNormalizationTests(unittest.TestCase):
    def test_only_normalizes_explicit_weeks(self):
        self.assertEqual(
            normalize_transcript("십일주차랑 열한 주차, 십오 주차에 확인해 줘. 12주에, 14 주차에는 되나요?"),
            "11주차랑 11주차, 15주차에 확인해 줘. 12주에, 14주차에는 되나요?",
        )

    def test_keeps_units_and_restrictions(self):
        text = "브레드 보드 두개만 빌리고 서보모터 네 개와 아두이노 한대를 반납해요."
        expected = "브레드보드 2개만 빌리고 서보모터 4개와 아두이노 1대를 반납해요."
        self.assertEqual(normalize_transcript(text), expected)
        self.assertEqual(normalize_transcript(expected), expected)
        self.assertEqual(normalize_transcript("두 대를 빌려요. 20 개와 스무 개."), "2대를 빌려요. 20개와 20개.")

    def test_does_not_infer_week_quantity_or_action(self):
        self.assertEqual(
            normalize_transcript("13주 준비물 알려 줘. 서보모터 다섯 개 대여할게요. 다시 확인해 줘."),
            "13주 준비물 알려 줘. 서보모터 5개 대여할게요. 다시 확인해 줘.",
        )
        self.assertEqual(normalize_transcript("두 대를 빌리고 싶어요."), "2대를 빌리고 싶어요.")
        for text in ("서보모터 반납할게요.", "잘 수 있나요?"):
            with self.subTest(text=text):
                self.assertEqual(normalize_transcript(text), text)

    def test_preserves_normal_words_and_ambiguous_counts(self):
        for text in (
            "요즘 세대와 열대 기후를 알아봐요.", "북쪽은 한대 기후예요.", "네 개가 짖어요.",
            "아두이노 세대가 바뀌었어요.", "아두이노 세대 확인해 주세요.",
            "아두이노를 그렇게 한대.", "두개골을 확인해요.",
            "한 두 개가 남았어요.", "한 ~ 두 개 정도예요.", "1.5 개가 남았어요.",
        ):
            with self.subTest(text=text):
                self.assertEqual(normalize_transcript(text), text)
