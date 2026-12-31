"""Automated test suite for ZPD·DAILY modular backend and Admin console."""
from __future__ import annotations

import json
import os
import shutil
import tempfile
import unittest

from zpd import config, create_app
from zpd.services import blacklist


class ZpdAppTestCase(unittest.TestCase):
    def setUp(self):
        self.tmpdir = tempfile.mkdtemp(prefix="zpd_test_")
        self.orig_env = dict(os.environ)

        os.environ["ZPD_DB"] = os.path.join(self.tmpdir, "test.db")
        os.environ["ZPD_LOG"] = os.path.join(self.tmpdir, "learning-log.json")
        os.environ["ZPD_API_TOKEN"] = "test-secret-token-123"

        # Copy blacklist to temp so CRUD tests don't mutate repo data/blacklist.json
        bl_copy = os.path.join(self.tmpdir, "blacklist.json")
        shutil.copyfile(os.path.join(config.ROOT, "data", "blacklist.json"), bl_copy)
        os.environ["ZPD_BLACKLIST"] = bl_copy

        # Isolate disk writes for articles/md during tests
        self._orig_articles_dir = config.ARTICLES_DIR
        self._orig_md_dir = config.MD_DIR
        self.test_articles_dir = os.path.join(self.tmpdir, "articles")
        self.test_md_dir = os.path.join(self.tmpdir, "md")
        shutil.copytree(self._orig_articles_dir, self.test_articles_dir)
        shutil.copytree(self._orig_md_dir, self.test_md_dir)
        config.ARTICLES_DIR = self.test_articles_dir
        config.MD_DIR = self.test_md_dir

        self.app = create_app(bootstrap_disk=True)
        self.app.config["TESTING"] = True
        self.client = self.app.test_client()
        self.token = "test-secret-token-123"
        self.headers = {"X-ZPD-Token": self.token}

    def tearDown(self):
        config.ARTICLES_DIR = self._orig_articles_dir
        config.MD_DIR = self._orig_md_dir
        os.environ.clear()
        os.environ.update(self.orig_env)
        blacklist._CACHE.update({"path": None, "mtime": None, "data": None})
        shutil.rmtree(self.tmpdir, ignore_errors=True)

    # ---------- Public Routes & Disk Bootstrap ----------

    def test_bootstrap_and_public_pages(self):
        r = self.client.get("/api/health")
        self.assertEqual(r.status_code, 200)
        data = r.get_json()
        self.assertTrue(data["ok"])
        self.assertGreaterEqual(data["articles"], 3)
        self.assertGreaterEqual(data["latest"], "2026-12-27")

        idx = self.client.get("/")
        self.assertEqual(idx.status_code, 200)
        body = idx.get_data(as_text=True)
        self.assertIn("/assets/theme.css", body)
        self.assertIn("/admin", body)
        self.assertIn("俄国文学", body)

        arch = self.client.get("/archive.html")
        self.assertEqual(arch.status_code, 200)
        self.assertIn("2026.12.27", arch.get_data(as_text=True))

        art = self.client.get("/articles/2026-12-27/lit-01-onegin.html")
        self.assertEqual(art.status_code, 200)
        self.assertIn("/assets/theme.css", art.get_data(as_text=True))

        md = self.client.get("/md/2026-12-27/lit-01-onegin.md")
        self.assertEqual(md.status_code, 200)
        self.assertIn("# ", md.get_data(as_text=True))
        self.assertGreater(len(md.get_data(as_text=True)), 300)

        admin_page = self.client.get("/admin")
        self.assertEqual(admin_page.status_code, 200)
        self.assertIn("最近发展区 · 管理后台", admin_page.get_data(as_text=True))

    # ---------- Auth ----------

    def test_auth_enforcement(self):
        self.assertEqual(self.client.get("/api/context").status_code, 401)
        self.assertEqual(self.client.get("/api/admin/overview").status_code, 401)
        self.assertEqual(self.client.get(f"/api/admin/auth/verify?token={self.token}").status_code, 200)
        self.assertEqual(self.client.get("/api/admin/overview", headers=self.headers).status_code, 200)

    # ---------- External Ingest API ----------

    def test_external_ingest_validation_and_blacklist(self):
        bad_blacklisted = {
            "date": "2026-12-27",
            "articles": [{
                "kind": "jd",
                "form": "prose",
                "slug": "jd-99-test",
                "title": "人工智能编程算法指南",
                "subtitle": "测试黑名单拦截",
                "source": "TestSource",
                "src_url": "https://example.com/ai",
                "domain": "思想与方法",
                "claim": "核心刺点",
                "prose": [
                    {"p": "第一段"},
                    {"quote": {"zh": "一"}},
                    {"quote": {"zh": "二"}},
                    {"quote": {"zh": "三"}},
                ],
            }],
        }
        r = self.client.post(f"/api/articles?token={self.token}", json=bad_blacklisted)
        self.assertEqual(r.status_code, 422)
        self.assertIn("blacklist", r.get_json()["results"][0]["error"])

        good_payload = {
            "date": "2026-12-27",
            "articles": [{
                "kind": "jd",
                "form": "prose",
                "slug": "jd-01-example",
                "seq": 1,
                "title": "地图为什么总在说谎",
                "subtitle": "任何一张把球面摊平的纸，都必须先决定要扭曲什么。",
                "source": "Aeon",
                "author": "Jane Doe",
                "src_title": "Why Every Map Lies",
                "src_url": "https://example.com/maps",
                "domain": "文化与思维",
                "claim": "制图学不是测绘术，而是取舍术。",
                "tags": ["地图", "历史"],
                "prose": [
                    {"p": "第一段背景介绍。"},
                    {"quote": {"en": "Quote 1", "zh": "引文一", "why": "批注一"}},
                    {"p": "第二段展开。"},
                    {"quote": {"en": "Quote 2", "zh": "引文二", "why": "批注二"}},
                    {"quote": {"en": "Quote 3", "zh": "引文三", "why": "批注三"}},
                    {"p": "结尾事实。"},
                ],
            }],
        }
        r2 = self.client.post(f"/api/articles?token={self.token}", json=good_payload)
        self.assertEqual(r2.status_code, 200)
        self.assertTrue(r2.get_json()["ok"])
        self.assertEqual(self.client.get("/articles/2026-12-27/jd-01-example.html").status_code, 200)

        r3 = self.client.delete(f"/api/articles/2026-12-27/jd-01-example?token={self.token}")
        self.assertEqual(r3.status_code, 200)
        self.assertEqual(self.client.get("/articles/2026-12-27/jd-01-example.html").status_code, 404)

    # ---------- Admin Articles CRUD ----------

    def test_admin_article_crud(self):
        create_res = self.client.post(
            "/api/admin/articles",
            headers=self.headers,
            json={
                "date": "2026-12-28",
                "slug": "jd-01-manual",
                "title": "后台新建的精读文章",
                "subtitle": "副标题测试",
                "domain": "时间与宇宙",
                "source": "自采长文",
                "src_url": "https://example.com/manual",
                "claim": "一句核心刺点",
                "tags": "时间, 宇宙",
                "md_body": "第一段正文内容。\n\n> 原文引句\n> 中文翻译\n> 简短批注\n\n第二段正文内容。",
            },
        )
        self.assertEqual(create_res.status_code, 200)
        self.assertTrue(create_res.get_json()["ok"])

        detail = self.client.get("/api/admin/articles/2026-12-28/jd-01-manual", headers=self.headers)
        self.assertEqual(detail.status_code, 200)
        self.assertEqual(detail.get_json()["article"]["meta"]["title"], "后台新建的精读文章")

        # Edit and update title
        edit_res = self.client.post(
            "/api/admin/articles",
            headers=self.headers,
            json={
                "orig_date": "2026-12-28",
                "orig_slug": "jd-01-manual",
                "date": "2026-12-28",
                "slug": "jd-01-manual",
                "title": "后台修改后的标题",
                "subtitle": "更新后的副标题",
                "domain": "时间与宇宙",
                "source": "自采长文",
                "src_url": "https://example.com/manual",
                "claim": "更新后的刺点",
                "md_body": "更新后的正文内容。",
            },
        )
        self.assertEqual(edit_res.status_code, 200)
        page_html = self.client.get("/articles/2026-12-28/jd-01-manual.html").get_data(as_text=True)
        self.assertIn("后台修改后的标题", page_html)

        # Delete
        del_res = self.client.delete("/api/admin/articles/2026-12-28/jd-01-manual", headers=self.headers)
        self.assertEqual(del_res.status_code, 200)
        self.assertTrue(del_res.get_json()["deleted"])

    # ---------- Admin Content Themes CRUD ----------

    def test_admin_content_themes_crud(self):
        r = self.client.get("/api/admin/themes", headers=self.headers)
        self.assertEqual(r.status_code, 200)
        self.assertGreaterEqual(len(r.get_json()["items"]), 12)

        c = self.client.post(
            "/api/admin/themes",
            headers=self.headers,
            json={
                "domain": "文明与未来",
                "title": "百年建筑与城市记忆",
                "description": "为什么有些街区历经百年依然有生命力？",
                "priority": 10,
                "tags": "城市, 建筑",
            },
        )
        self.assertEqual(c.status_code, 201)
        tid = c.get_json()["theme"]["id"]

        # Appears in /api/context unused_themes
        ctx = self.client.get("/api/context", headers=self.headers).get_json()
        self.assertTrue(any(t["theme"] == "百年建筑与城市记忆" for t in ctx["unused_themes"]))

        # Mark as used
        u = self.client.put(f"/api/admin/themes/{tid}", headers=self.headers, json={"status": "used"})
        self.assertEqual(u.status_code, 200)
        self.assertEqual(u.get_json()["theme"]["status"], "used")

        # Delete
        d = self.client.delete(f"/api/admin/themes/{tid}", headers=self.headers)
        self.assertEqual(d.status_code, 200)

    # ---------- Admin Blacklist CRUD ----------

    def test_admin_blacklist_crud(self):
        r = self.client.post(
            "/api/admin/blacklist",
            headers=self.headers,
            json={"id": "custom_test", "name": "测试禁用类", "keywords": ["禁词甲", "禁词乙"]},
        )
        self.assertEqual(r.status_code, 200)
        self.assertIsNotNone(blacklist.check_text("这里有禁词甲"))

        d = self.client.delete("/api/admin/blacklist/custom_test", headers=self.headers)
        self.assertEqual(d.status_code, 200)
        self.assertIsNone(blacklist.check_text("这里有禁词甲"))

    # ---------- Admin Visual Theme CRUD ----------

    def test_admin_visual_theme_crud(self):
        r = self.client.get("/api/admin/visual-theme", headers=self.headers)
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.get_json()["current"]["active_preset"], "forest-night")

        u = self.client.put(
            "/api/admin/visual-theme",
            headers=self.headers,
            json={
                "active_preset": "paper-daylight",
                "scheme": "light",
                "site_tagline": "自定义导语文案测试",
                "vars": {"--accent": "#116655"},
            },
        )
        self.assertEqual(u.status_code, 200)

        css = self.client.get("/assets/theme.css").get_data(as_text=True)
        self.assertIn("--accent: #116655;", css)
        self.assertIn("color-scheme: light;", css)

        idx = self.client.get("/").get_data(as_text=True)
        self.assertIn("自定义导语文案测试", idx)

        # Reject invalid CSS color injection
        bad = self.client.put(
            "/api/admin/visual-theme",
            headers=self.headers,
            json={"vars": {"--accent": "red; background:url(evil)"}},
        )
        self.assertEqual(bad.status_code, 400)

    # ---------- Prompt Management & Live Sync ----------

    def test_prompt_page_and_admin_prompts(self):
        p = self.client.get("/prompt.html")
        self.assertEqual(p.status_code, 200)
        body = p.get_data(as_text=True)
        self.assertIn("v7.5", body)
        self.assertIn("40 项打散书单", body)
        self.assertIn("书墙精读", body)
        self.assertIn("1467 本", body)
        self.assertIn("第二批书单", body)

        lst = self.client.get("/api/admin/prompts", headers=self.headers)
        self.assertEqual(lst.status_code, 200)
        items = lst.get_json()["items"]
        self.assertTrue(any(x["id"] == "daily-editor" for x in items))

        # Test saving into isolated temp DATA_DIR
        orig_data_dir = config.DATA_DIR
        tmp_data = os.path.join(self.tmpdir, "data_prompts")
        os.makedirs(tmp_data, exist_ok=True)
        config.DATA_DIR = tmp_data
        try:
            u = self.client.put(
                "/api/admin/prompts/daily-editor",
                headers=self.headers,
                json={"content": "# 测试提示词 v6.1\n\n四维打分测试内容"},
            )
            self.assertEqual(u.status_code, 200)
            p2 = self.client.get("/prompt.html").get_data(as_text=True)
            self.assertIn("测试提示词 v6.1", p2)
        finally:
            config.DATA_DIR = orig_data_dir

    # ---------- Backward-Compatible Script Wrappers ----------

    def test_legacy_script_imports(self):
        import importlib
        for mod_name in (
            "scripts.store",
            "scripts.blacklist",
            "scripts.jd_render",
            "scripts.article_render",
            "scripts.build_site",
        ):
            mod = importlib.import_module(mod_name)
            self.assertIsNotNone(mod)


if __name__ == "__main__":
    unittest.main(verbosity=2)
