from unittest import TestCase
from unittest.mock import Mock,patch
from inline_review import preview, selected, check, publish


class Inline(TestCase):
    def setUp(self):
        self.r = dict(pr="sample/repo/1",sha="abc",findings=[dict(file="x.py",line=4,message="Wrong value",evidence="x=2")])
        self.c = preview(self.r)[0]
        self.live = dict(sha="abc", files=[dict(filename="x.py",patch="@@ -4 +4 @@\n-x=1\n+x=2")])

    def test_clean_advice(self):
        self.r["findings"][0]["message"]="Hard-coded values (magic numbers) reduce maintainability"
        self.assertFalse(preview(self.r)[0])

    def test_bad_ids(self):
        for key in ("0","2","-1",""):
            with self.assertRaises(ValueError):
                selected(key,self.c)

    def test_changed(self):
        self.live["sha"]="def"
        with self.assertRaises(ValueError):
            check(self.r,self.c,self.live)

    def test_bad_quote(self):
        self.r["findings"][0]["evidence"]="x=3"
        with self.assertRaises(ValueError):
            check(self.r,self.c,self.live)

    def test_scope(self):
        with self.assertRaises(ValueError):
            publish(self.r,self.c,Mock(),"other/repo")

    @patch("inline_review.get_pull_request")
    def test_cancel(self,fetch):
        fetch.return_value=self.live
        client=Mock()
        publish(self.r,self.c,client,"sample/repo",lambda _: "")
        client.post.assert_not_called()

    @patch("inline_review.get_pull_request")
    def test_submit(self,fetch):
        fetch.return_value=self.live
        client=Mock()
        client.get.return_value.raise_for_status.return_value.json.side_effect=[[],dict(state="open",head=dict(sha="abc"))]
        client.post.return_value.raise_for_status.return_value.json.return_value={"html_url":"mock"}
        publish(self.r,self.c,client,"sample/repo",lambda _:"POST sample/repo/1")
        payload = client.post.call_args.kwargs["json"]
        self.assertEqual(payload["event"],"COMMENT")
        self.assertEqual(payload["comments"][0]["side"],"RIGHT")
        client.get.return_value.raise_for_status.return_value.json.side_effect=[[dict(body=payload["body"])]]
        publish(self.r,self.c,client,"sample/repo",lambda _:"POST sample/repo/1")
        client.post.assert_called_once()
