"""Isolated catalog regression; no real release or provider calls."""
from unittest import TestCase, mock
from vaultwarden_oci import update_appliance as owner
from vaultwarden_oci.update_versions import UpdateError

def release(tag):
    return dict(tag_name=tag,draft=False,prerelease=False,
                tarball_url="https://api.github.com/repos/killer23d/VaultWarden-OCI/tarball/"+tag,
                published_at="2026-12-20T00:00:00Z")

class StableCatalogOrderingTests(TestCase):
    def test_out_of_order_backfill(self):
        self.assertEqual(owner.select_stable_release([release("v1.9.0"), release("v1.10.0")]).tag,"v1.10.0")

    def test_greatest_across_pages(self):
        pages = [[release("v1.0.0")]+[{"draft":True}]*99,[release("v2.0.0")]]
        getter=mock.Mock(side_effect=pages)
        self.assertEqual(owner.latest_project_release(getter=getter).tag,"v2.0.0")
        self.assertEqual(getter.call_count,2)

    def test_ambiguous_aliases_and_duplicate(self):
        for other in ("1.0.0", "v1.0.0"):
            with self.subTest(other=other), self.assertRaisesRegex(UpdateError,"duplicate"):
                owner.select_stable_release([release("v1.0.0"),release(other)])

    def test_ambiguous_later_page(self):
        with self.assertRaisesRegex(UpdateError,"duplicate"):
            owner.latest_project_release(getter=mock.Mock(side_effect=[
                [release("v1.0.0")]+[{"draft":True}]*99,[release("1.0.0")]]))

    def test_bad_later_entry_is_not_ignored(self):
        for invalid in (release("v2.0.0-rc.1"), release("garbage"),
                        {**release("v2.0.0"),"draft":"false"},
                        {**release("v2.0.0"),"tarball_url":None}):
            with self.subTest(invalid=invalid), self.assertRaises(UpdateError):
                owner.select_stable_release([release("v1.0.0"),invalid])

    def test_full_bound_is_not_no_release_or_proven_newest(self):
        with mock.patch.object(owner,"MAX_RELEASE_PAGES",2):
            for first in ({"draft":True},release("v1.0.0")):
                with self.subTest(first=first),self.assertRaisesRegex(UpdateError,"pagination bound"):
                    owner.latest_project_release(getter=mock.Mock(side_effect=[
                        [first]+[{"draft":True}]*99,[{"draft":True}]*100]))

    def test_newest_unavailable_does_not_silently_fall_back(self):
        getter=mock.Mock(side_effect=[[release("v1.0.0"),release("v2.0.0")], {"immutable": False}])
        download=mock.Mock(side_effect=UpdateError("archive unavailable"))
        with self.assertRaisesRegex(UpdateError,"immutable metadata"):
            with owner.candidate_source(None,getter=getter,downloader=download):
                self.fail("unavailable source was admitted")
        download.assert_not_called()
        self.assertTrue(getter.call_args.args[0].endswith("/releases/tags/v2.0.0"))

    def test_same_older_and_prerelease_availability_policy_unchanged(self):
        self.assertFalse(owner._recommended_availability("2.0.0","2.0.0")[0])
        self.assertFalse(owner._recommended_availability("2.0.0","1.9.0")[0])
        self.assertTrue(owner._recommended_availability("2.0.0-rc.32","2.0.0")[0])

    def test_bad_flags_on_excluded_entries_fail_closed(self):
        for invalid in ({"draft": True, "prerelease": "false"},
                        {"draft": 1, "prerelease": True}):
            with self.subTest(invalid=invalid), self.assertRaises(UpdateError):
                owner.select_stable_release([release("v1.0.0"), invalid])

    def test_archive_url_cannot_disagree_with_stable_tag(self):
        for suffix in ("v1.0.0", "v2.0.0?ref=other", "v2.0.0/../other"):
            invalid = {**release("v2.0.0"), "tarball_url":
                       "https://api.github.com/repos/killer23d/VaultWarden-OCI/tarball/" + suffix}
            with self.subTest(suffix=suffix), self.assertRaises(UpdateError):
                owner.select_stable_release([release("v1.0.0"), invalid])
