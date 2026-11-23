import unittest

from utils.public_data_api import _extract_items, _normalize_service_key


class PublicDataApiHelperTests(unittest.TestCase):
    def test_extract_items_response_body_items(self):
        data = {"response": {"body": {"items": [{"foodNm": "비빔밥"}]}}}
        self.assertEqual(_extract_items(data)[0]["foodNm"], "비빔밥")

    def test_extract_items_nested_item(self):
        data = {"response": {"body": {"items": {"item": [{"BPLC_NM": "테스트식당"}]}}}}
        self.assertEqual(_extract_items(data)[0]["BPLC_NM"], "테스트식당")

    def test_encoded_service_key_is_decoded_once(self):
        self.assertEqual(_normalize_service_key("abc%2Bdef%3D"), "abc+def=")


if __name__ == "__main__":
    unittest.main()
