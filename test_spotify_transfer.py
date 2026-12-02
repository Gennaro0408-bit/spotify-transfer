"""Test offline: python3 -m unittest test_spotify_transfer"""
import unittest
from unittest import mock
import spotify_transfer as st

PAGES = {
    "/me": {"id": "me"},
    "/me/playlists": {"items": [
        {"id": "p1", "name": "Mia", "owner": {"id": "me"}, "public": False, "description": "d", "uri": "spotify:playlist:p1"},
        {"id": "p2", "name": "Altrui", "owner": {"id": "x"}, "uri": "spotify:playlist:p2"},
    ], "next": None},
    "/playlists/p1/items": {"items": [
        {"item": {"uri": "spotify:track:a"}}, {"item": None}, {"is_local": True, "item": {"uri": "spotify:local:z"}},
    ], "next": "page2"},
    "page2": {"items": [{"track": {"uri": "spotify:track:b"}}], "next": None},
    "/me/albums": {"items": [{"album": {"uri": "spotify:album:x"}}], "next": None},
    "/me/following": {"artists": {"items": [{"uri": "spotify:artist:1"}], "next": "art2"}},
    "art2": {"artists": {"items": [{"uri": "spotify:artist:2"}], "next": None}},
    "/me/tracks": {"items": [{"track": {"uri": f"spotify:track:l{i}"}} for i in range(45)], "next": None},
}


class T(unittest.TestCase):
    def test_roundtrip(self):
        with mock.patch.object(st, "api", lambda m, p, *a, **k: PAGES[p]):
            lib = st.export_library()
        self.assertEqual(lib["playlists"][0]["uris"], ["spotify:track:a", "spotify:track:b"])
        self.assertEqual(lib["followed"], [{"name": "Altrui", "uri": "spotify:playlist:p2"}])
        self.assertEqual(len(lib["liked"]), 45)
        self.assertEqual(lib["albums"], ["spotify:album:x"])
        self.assertEqual(lib["artists"], ["spotify:artist:1", "spotify:artist:2"])

        calls = []
        fake = lambda m, p, params=None, body=None: calls.append((m, p, params, body)) or {"id": "new"}
        with mock.patch.object(st, "api", fake):
            st.import_library(lib)
        self.assertEqual(calls[0][:2], ("POST", "/me/playlists"))
        self.assertEqual(calls[1], ("POST", "/playlists/new/items", None, {"uris": ["spotify:track:a", "spotify:track:b"]}))
        saves = [c[2]["uris"].split(",") for c in calls if c[1] == "/me/library"]
        self.assertEqual([len(s) for s in saves], [40, 9])  # 1 playlist + 2 artisti + 1 album + 45 brani
        self.assertEqual(saves[0][:5], ["spotify:playlist:p2", "spotify:artist:1", "spotify:artist:2",
                                        "spotify:album:x", "spotify:track:l44"])

    def test_reset(self):
        lib = {"playlists": [{"uri": "spotify:playlist:p1"}], "followed": [{"uri": "spotify:playlist:p2"}],
               "artists": ["spotify:artist:1"], "albums": ["spotify:album:x"],
               "liked": [f"spotify:track:l{i}" for i in range(40)]}
        calls = []
        with mock.patch.object(st, "api", lambda m, p, params=None, body=None: calls.append((m, p, params))):
            st.reset_library(lib)
        self.assertTrue(all(c[:2] == ("DELETE", "/me/library") for c in calls))
        removed = [u for c in calls for u in c[2]["uris"].split(",")]
        self.assertEqual([len(c[2]["uris"].split(",")) for c in calls], [40, 4])
        self.assertEqual(removed[:4], ["spotify:playlist:p1", "spotify:playlist:p2", "spotify:artist:1", "spotify:album:x"])

    def test_files(self):
        import tempfile, os, json
        with tempfile.TemporaryDirectory() as d, mock.patch.object(st, "HERE", d):
            a = st.save_lib({"playlists": [], "liked": ["x"]}, "libreria", {"id": "u1", "display_name": "Mario Rossi/!"})
            self.assertTrue(os.path.basename(a).startswith("libreria_Mario_Rossi_"))
            os.utime(a, (1, 1))  # più vecchio
            b = st.save_lib({"playlists": [], "liked": []}, "backup", {"id": "u2", "display_name": None})
            with open(os.path.join(d, "altro.json"), "w") as f: f.write("{}")  # ignorato
            with mock.patch("builtins.input", return_value="2"), mock.patch("builtins.print"):
                self.assertEqual(st.choose_library(), a)  # 1 = backup recente, 2 = libreria
            with mock.patch("builtins.input", return_value="9"), mock.patch("builtins.print"):
                self.assertRaises(SystemExit, st.choose_library)


if __name__ == "__main__":
    unittest.main()
