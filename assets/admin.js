/* ZPD·DAILY Admin Console SPA */
(function () {
  'use strict';

  var TOKEN_KEY = 'zpd_admin_token';
  var state = {
    token: '',
    domains: [],
    dates: [],
    articles: [],
    topics: [],
    blacklist: [],
    prompts: [],
    activePromptId: 'daily-editor',
    visual: null,
    presets: [],
    activeTab: 'overview',
  };

  var COLOR_LABELS = {
    '--paper': '主背景纸色',
    '--paper-2': '次级底色',
    '--card': '卡片底色',
    '--ink': '主文字色',
    '--ink-2': '正文文字色',
    '--muted': '辅助灰字',
    '--line': '细分割线',
    '--line-strong': '强调边框',
    '--accent': '主强调色',
    '--accent-2': '高亮强调色',
    '--accent-soft': '强调色浅底',
    '--amber': '暖琥珀点缀',
    '--amber-soft': '琥珀浅底',
  };

  var TAB_META = {
    overview: ['OVERVIEW', '仪表盘概览'],
    articles: ['ARTICLES', '文章管理'],
    topics: ['TOPICS', '选题主题池'],
    blacklist: ['BLACKLIST', '主题黑名单'],
    prompts: ['PROMPTS', '提示词管理'],
    appearance: ['APPEARANCE', '站点外观主题'],
  };

  function $(id) { return document.getElementById(id); }

  function esc(str) {
    return String(str == null ? '' : str)
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;');
  }

  function toast(msg, isErr) {
    var box = document.createElement('div');
    box.className = 'toast' + (isErr ? ' err' : '');
    box.textContent = msg;
    $('toastStack').appendChild(box);
    setTimeout(function () { box.remove(); }, 3200);
  }

  function apiFetch(path, opts) {
    opts = opts || {};
    var sep = path.indexOf('?') >= 0 ? '&' : '?';
    var url = path + sep + 'token=' + encodeURIComponent(state.token);
    var headers = Object.assign({ 'X-ZPD-Token': state.token }, opts.headers || {});
    if (opts.body && typeof opts.body !== 'string') {
      headers['Content-Type'] = 'application/json';
      opts.body = JSON.stringify(opts.body);
    }
    return fetch(url, Object.assign({}, opts, { headers: headers })).then(function (r) {
      return r.json().catch(function () { return { ok: false, error: '响应解析失败' }; }).then(function (data) {
        if (!r.ok || data.ok === false) {
          throw new Error(data.error || ('HTTP ' + r.status));
        }
        return data;
      });
    });
  }

  /* ---------- Auth ---------- */
  function verifyAndEnter(token, silent) {
    state.token = (token || '').trim();
    if (!state.token) return Promise.resolve(false);
    return apiFetch('/api/admin/auth/verify')
      .then(function () {
        localStorage.setItem(TOKEN_KEY, state.token);
        $('authGate').hidden = true;
        $('adminShell').hidden = false;
        $('authError').hidden = true;
        return loadAll();
      })
      .catch(function (err) {
        if (!silent) {
          $('authError').textContent = '验证失败：' + err.message;
          $('authError').hidden = false;
        }
        localStorage.removeItem(TOKEN_KEY);
        $('authGate').hidden = false;
        $('adminShell').hidden = true;
      });
  }

  function populateDomainSelects(domains) {
    state.domains = domains || [];
    ['artDomainFilter', 'topicDomainFilter'].forEach(function (id) {
      var el = $(id);
      var prev = el.value;
      el.innerHTML = '<option value="">全部板块</option>' +
        state.domains.map(function (d) { return '<option value="' + esc(d) + '">' + esc(d) + '</option>'; }).join('');
      el.value = prev;
    });
    ['artDomain', 'topicDomain'].forEach(function (id) {
      var el = $(id);
      el.innerHTML = state.domains.map(function (d) {
        return '<option value="' + esc(d) + '">' + esc(d) + '</option>';
      }).join('');
    });
  }

  /* ---------- Overview ---------- */
  function loadOverview() {
    return apiFetch('/api/admin/overview').then(function (res) {
      var s = res.stats;
      populateDomainSelects(res.domains);
      state.dates = res.dates || [];

      var dateFilter = $('artDateFilter');
      var prevDate = dateFilter.value;
      dateFilter.innerHTML = '<option value="">全部日期</option>' +
        state.dates.map(function (d) {
          return '<option value="' + esc(d.date) + '">' + esc(d.date) + ' (' + d.count + '篇)</option>';
        }).join('');
      dateFilter.value = prevDate;

      $('kpiGrid').innerHTML = [
        { label: '已发布文章', val: s.articles_total, sub: '共 ' + s.days_total + ' 天 · 最新 ' + (s.latest_date || '无') },
        { label: '选题主题池', val: s.themes_total, sub: '待写 ' + s.themes_unused + ' · 已写 ' + s.themes_used },
        { label: '黑名单规则', val: s.blacklist_keywords, sub: s.blacklist_categories + ' 个拦截分类' },
        { label: '启用信源', val: s.sources_enabled + ' / ' + s.sources_total, sub: '当前外观：' + (res.visual_theme.active_preset || 'default') },
      ].map(function (k) {
        return '<div class="kpi-card"><div class="kpi-label">' + esc(k.label) +
          '</div><div class="kpi-value">' + esc(k.val) +
          '</div><div class="kpi-sub">' + esc(k.sub) + '</div></div>';
      }).join('');

      $('datesSummary').innerHTML = state.dates.length
        ? state.dates.map(function (d) {
            return '<div class="date-row"><strong>' + esc(d.date) + '</strong><span>' + d.count + ' 篇文章</span></div>';
          }).join('')
        : '<p class="hint-text">暂无收录日期</p>';
    });
  }

  /* ---------- Articles ---------- */
  function loadArticles() {
    var params = new URLSearchParams();
    var q = $('artSearch').value.trim();
    var date = $('artDateFilter').value;
    var domain = $('artDomainFilter').value;
    var kind = $('artKindFilter').value;
    if (q) params.set('q', q);
    if (date) params.set('date', date);
    if (domain) params.set('domain', domain);
    if (kind) params.set('kind', kind);

    return apiFetch('/api/admin/articles?' + params.toString()).then(function (res) {
      state.articles = res.items || [];
      var tbody = $('articlesTbody');
      if (!state.articles.length) {
        tbody.innerHTML = '<tr><td colspan="6" style="text-align:center;color:var(--muted);padding:32px">暂无匹配文章</td></tr>';
        return;
      }
      tbody.innerHTML = state.articles.map(function (a) {
        var tags = (a.tags || []).map(function (t) { return '<span class="pill">#' + esc(t) + '</span>'; }).join('');
        return '<tr>' +
          '<td class="mono">#' + String(a.seq || 0).padStart(2, '0') + '<div class="cell-sub">' + esc(a.kind) + '</div></td>' +
          '<td><div class="cell-title">' + esc(a.title) + '</div>' +
            '<div class="cell-sub">' + esc(a.subtitle || '') + '</div>' +
            (tags ? '<div class="cell-tags">' + tags + '</div>' : '') + '</td>' +
          '<td class="mono">' + esc(a.date) + '<div class="cell-sub">' + esc(a.slug) + '</div></td>' +
          '<td><span class="pill">' + esc(a.domain || '-') + '</span></td>' +
          '<td>' + esc(a.source || '-') + '<div class="cell-sub">约 ' + esc(a.read || 6) + ' 分钟</div></td>' +
          '<td><div class="row-actions">' +
            '<a class="btn btn-sm btn-ghost" href="/' + esc(a.file) + '" target="_blank" rel="noopener">预览</a>' +
            '<a class="btn btn-sm btn-ghost" href="/md/' + esc(a.date) + '/' + esc(a.slug) + '.md" target="_blank" rel="noopener">MD</a>' +
            '<button type="button" class="btn btn-sm btn-secondary" data-edit-art="' + esc(a.date + '|' + a.slug) + '">编辑</button>' +
            '<button type="button" class="btn btn-sm btn-danger" data-del-art="' + esc(a.date + '|' + a.slug) + '">删除</button>' +
          '</div></td>' +
          '</tr>';
      }).join('');
    });
  }

  function openArticleModal(articleDetail) {
    $('articleForm').reset();
    if (!articleDetail) {
      $('articleModalTitle').textContent = '新建精读文章';
      $('artOrigDate').value = '';
      $('artOrigSlug').value = '';
      $('artDate').value = new Date().toISOString().slice(0, 10);
      $('artRead').value = 6;
      $('artStrictQuotes').checked = false;
      $('artSkipBlacklist').checked = false;
    } else {
      var m = articleDetail.meta || {};
      $('articleModalTitle').textContent = '编辑文章 · ' + (m.slug || articleDetail.slug);
      $('artOrigDate').value = articleDetail.date;
      $('artOrigSlug').value = articleDetail.slug;
      $('artDate').value = articleDetail.date;
      $('artSlug').value = articleDetail.slug;
      $('artSeq').value = articleDetail.seq || m.seq || '';
      $('artTitle').value = m.title || '';
      $('artDomain').value = m.domain || state.domains[0] || '';
      $('artSubtitle').value = m.subtitle || '';
      $('artClaim').value = m.claim || '';
      $('artSource').value = m.source || '';
      $('artAuthor').value = m.author || '';
      $('artPubDate').value = m.pub_date || '';
      $('artSrcTitle').value = m.src_title || '';
      $('artSrcUrl').value = m.src_url || '';
      $('artTags').value = (m.tags || []).join(', ');
      $('artRead').value = m.read || 6;
      $('artEditorNote').value = m.editor_note || '';
      $('artMdBody').value = articleDetail.md_body || '';
      $('artStrictQuotes').checked = false;
      $('artSkipBlacklist').checked = true;
    }
    $('articleModal').hidden = false;
  }

  /* ---------- Topics ---------- */
  function loadTopics() {
    var params = new URLSearchParams();
    var q = $('topicSearch').value.trim();
    var domain = $('topicDomainFilter').value;
    var status = $('topicStatusFilter').value;
    if (q) params.set('q', q);
    if (domain) params.set('domain', domain);
    if (status) params.set('status', status);

    return apiFetch('/api/admin/themes?' + params.toString()).then(function (res) {
      state.topics = res.items || [];
      var tbody = $('topicsTbody');
      if (!state.topics.length) {
        tbody.innerHTML = '<tr><td colspan="5" style="text-align:center;color:var(--muted);padding:32px">暂无匹配选题主题</td></tr>';
        return;
      }
      tbody.innerHTML = state.topics.map(function (t) {
        var stLabel = t.status === 'unused' ? '待写' : (t.status === 'used' ? '已写' : '归档');
        var nextStatus = t.status === 'unused' ? 'used' : 'unused';
        var tags = (t.tags || []).map(function (x) { return '<span class="pill">#' + esc(x) + '</span>'; }).join('');
        return '<tr>' +
          '<td><span class="pill">' + esc(t.domain) + '</span></td>' +
          '<td><div class="cell-title">' + esc(t.title) + '</div>' +
            '<div class="cell-sub">' + esc(t.description || '') + '</div>' +
            (tags ? '<div class="cell-tags">' + tags + '</div>' : '') + '</td>' +
          '<td><span class="pill pill-' + esc(t.status) + '">' + stLabel + '</span></td>' +
          '<td class="mono">' + esc(t.priority) + '</td>' +
          '<td><div class="row-actions">' +
            '<button type="button" class="btn btn-sm btn-ghost" data-toggle-topic="' + t.id + '" data-next="' + nextStatus + '">' +
              (nextStatus === 'used' ? '标为已写' : '恢复待写') + '</button>' +
            '<button type="button" class="btn btn-sm btn-secondary" data-edit-topic="' + t.id + '">编辑</button>' +
            '<button type="button" class="btn btn-sm btn-danger" data-del-topic="' + t.id + '">删除</button>' +
          '</div></td>' +
          '</tr>';
      }).join('');
    });
  }

  function openTopicModal(topic) {
    $('topicForm').reset();
    if (!topic) {
      $('topicModalTitle').textContent = '新建选题主题';
      $('topicId').value = '';
      $('topicStatus').value = 'unused';
      $('topicPriority').value = 0;
    } else {
      $('topicModalTitle').textContent = '编辑选题主题';
      $('topicId').value = topic.id;
      $('topicDomain').value = topic.domain;
      $('topicStatus').value = topic.status;
      $('topicTitle').value = topic.title;
      $('topicDesc').value = topic.description || '';
      $('topicPriority').value = topic.priority || 0;
      $('topicTags').value = (topic.tags || []).join(', ');
    }
    $('topicModal').hidden = false;
  }

  /* ---------- Blacklist ---------- */
  function loadBlacklist() {
    return apiFetch('/api/admin/blacklist').then(function (res) {
      state.blacklist = res.categories || [];
      $('blacklistGrid').innerHTML = state.blacklist.map(function (c) {
        var kws = (c.keywords || []).map(function (k) { return '<span>' + esc(k) + '</span>'; }).join('');
        return '<div class="bl-card">' +
          '<div class="bl-head">' +
            '<div><h4>' + esc(c.name) + '</h4><span class="mono muted">' + esc(c.id) + ' · ' + (c.keywords || []).length + ' 词</span></div>' +
            '<div class="row-actions">' +
              '<button type="button" class="btn btn-sm btn-secondary" data-edit-bl="' + esc(c.id) + '">编辑</button>' +
              '<button type="button" class="btn btn-sm btn-danger" data-del-bl="' + esc(c.id) + '">删除</button>' +
            '</div>' +
          '</div>' +
          '<div class="bl-kws">' + kws + '</div>' +
          '</div>';
      }).join('');
    });
  }

  function openBlacklistModal(cat) {
    $('blacklistForm').reset();
    if (!cat) {
      $('blacklistModalTitle').textContent = '新增黑名单分类';
      $('blId').readOnly = false;
    } else {
      $('blacklistModalTitle').textContent = '编辑黑名单分类 · ' + cat.name;
      $('blId').value = cat.id;
      $('blId').readOnly = true;
      $('blName').value = cat.name;
      $('blKeywords').value = (cat.keywords || []).join('\n');
    }
    $('blacklistModal').hidden = false;
  }

  /* ---------- Prompts ---------- */
  function renderActivePrompt() {
    var item = state.prompts.find(function (p) { return p.id === state.activePromptId; }) || state.prompts[0];
    if (!item) return;
    state.activePromptId = item.id;
    $('promptSelector').value = item.id;
    $('promptDocTitle').textContent = item.name;
    $('promptDocDesc').textContent = item.description;
    $('promptDocPath').textContent = item.path + ' · ' + item.chars + ' 字符';
    $('promptEditor').value = item.content || '';
  }

  function loadPrompts() {
    return apiFetch('/api/admin/prompts').then(function (res) {
      state.prompts = res.items || [];
      $('promptSelector').innerHTML = state.prompts.map(function (p) {
        return '<option value="' + esc(p.id) + '">' + esc(p.name) + '</option>';
      }).join('');
      renderActivePrompt();
    });
  }

  /* ---------- Visual Site Theme ---------- */
  function renderVisualThemeUI() {
    var cur = state.visual;
    if (!cur) return;
    $('presetGrid').innerHTML = state.presets.map(function (p) {
      var active = cur.active_preset === p.id ? ' active' : '';
      var keys = ['--paper', '--card', '--ink', '--accent', '--amber'];
      var swatches = keys.map(function (k) {
        return '<span class="swatch" style="background:' + esc(p.vars[k]) + '" title="' + esc(k) + '"></span>';
      }).join('');
      return '<div class="preset-card' + active + '" data-preset="' + esc(p.id) + '">' +
        '<div class="preset-swatches">' + swatches + '</div>' +
        '<h4>' + esc(p.name) + '</h4><p>' + esc(p.description) + '</p></div>';
    }).join('');

    $('vtSiteTitle').value = cur.site_title || '';
    $('vtScheme').value = cur.scheme || 'dark';
    $('vtTagline').value = cur.site_tagline || '';

    var vars = cur.vars || {};
    $('colorVarsGrid').innerHTML = Object.keys(COLOR_LABELS).map(function (k) {
      var val = vars[k] || '#000000';
      return '<label class="color-item">' +
        '<input type="color" data-css-var="' + esc(k) + '" value="' + esc(val) + '">' +
        '<span class="c-meta"><span class="c-name">' + esc(COLOR_LABELS[k]) + '</span>' +
        '<span class="c-hex" data-hex-for="' + esc(k) + '">' + esc(val) + '</span></span></label>';
    }).join('');
  }

  function loadVisualTheme() {
    return apiFetch('/api/admin/visual-theme').then(function (res) {
      state.visual = res.current;
      state.presets = res.presets || [];
      renderVisualThemeUI();
    });
  }

  function reloadThemeStylesheet() {
    var link = $('dynamicThemeLink');
    if (link) {
      link.href = '/assets/theme.css?t=' + Date.now();
    }
  }

  /* ---------- Navigation & Init ---------- */
  function switchTab(tab) {
    state.activeTab = tab;
    document.querySelectorAll('.side-link').forEach(function (btn) {
      btn.classList.toggle('active', btn.getAttribute('data-tab') === tab);
    });
    document.querySelectorAll('.tab-panel').forEach(function (sec) {
      sec.classList.toggle('active', sec.id === 'tab-' + tab);
    });
    var meta = TAB_META[tab] || ['ADMIN', '管理后台'];
    $('pageKicker').textContent = meta[0];
    $('pageTitle').textContent = meta[1];
  }

  function loadAll() {
    return Promise.all([loadOverview(), loadArticles(), loadTopics(), loadBlacklist(), loadPrompts(), loadVisualTheme()]);
  }

  function bindEvents() {
    $('authForm').addEventListener('submit', function (e) {
      e.preventDefault();
      verifyAndEnter($('tokenInput').value, false);
    });

    $('logoutBtn').addEventListener('click', function () {
      localStorage.removeItem(TOKEN_KEY);
      state.token = '';
      $('adminShell').hidden = true;
      $('authGate').hidden = false;
      $('tokenInput').value = '';
    });

    $('sideNav').addEventListener('click', function (e) {
      var btn = e.target.closest('.side-link');
      if (btn) switchTab(btn.getAttribute('data-tab'));
    });

    document.addEventListener('click', function (e) {
      var closeId = e.target.getAttribute('data-close');
      if (closeId) { $(closeId).hidden = true; return; }
      if (e.target.classList.contains('modal-backdrop')) { e.target.hidden = true; return; }

      var jump = e.target.getAttribute('data-jump');
      if (jump) { switchTab(jump); return; }

      var action = e.target.getAttribute('data-action');
      if (action === 'new-article') { switchTab('articles'); openArticleModal(null); return; }
      if (action === 'new-topic') { switchTab('topics'); openTopicModal(null); return; }

      var editArt = e.target.getAttribute('data-edit-art');
      if (editArt) {
        var parts = editArt.split('|');
        apiFetch('/api/admin/articles/' + encodeURIComponent(parts[0]) + '/' + encodeURIComponent(parts[1]))
          .then(function (res) { openArticleModal(res.article); })
          .catch(function (err) { toast(err.message, true); });
        return;
      }

      var delArt = e.target.getAttribute('data-del-art');
      if (delArt) {
        var dp = delArt.split('|');
        if (!confirm('确认删除文章 ' + dp[0] + '/' + dp[1] + '？（同步删除数据库与磁盘文件）')) return;
        apiFetch('/api/admin/articles/' + encodeURIComponent(dp[0]) + '/' + encodeURIComponent(dp[1]), { method: 'DELETE' })
          .then(function () { toast('文章已删除'); return Promise.all([loadOverview(), loadArticles()]); })
          .catch(function (err) { toast(err.message, true); });
        return;
      }

      var toggleTopic = e.target.getAttribute('data-toggle-topic');
      if (toggleTopic) {
        var nextSt = e.target.getAttribute('data-next');
        apiFetch('/api/admin/themes/' + toggleTopic, { method: 'PUT', body: { status: nextSt } })
          .then(function () { toast('主题状态已更新'); return Promise.all([loadOverview(), loadTopics()]); })
          .catch(function (err) { toast(err.message, true); });
        return;
      }

      var editTopic = e.target.getAttribute('data-edit-topic');
      if (editTopic) {
        var found = state.topics.find(function (t) { return String(t.id) === editTopic; });
        if (found) openTopicModal(found);
        return;
      }

      var delTopic = e.target.getAttribute('data-del-topic');
      if (delTopic) {
        if (!confirm('确认删除该选题主题？')) return;
        apiFetch('/api/admin/themes/' + delTopic, { method: 'DELETE' })
          .then(function () { toast('主题已删除'); return Promise.all([loadOverview(), loadTopics()]); })
          .catch(function (err) { toast(err.message, true); });
        return;
      }

      var editBl = e.target.getAttribute('data-edit-bl');
      if (editBl) {
        var blCat = state.blacklist.find(function (c) { return c.id === editBl; });
        if (blCat) openBlacklistModal(blCat);
        return;
      }

      var delBl = e.target.getAttribute('data-del-bl');
      if (delBl) {
        if (!confirm('确认删除黑名单分类 ' + delBl + '？')) return;
        apiFetch('/api/admin/blacklist/' + encodeURIComponent(delBl), { method: 'DELETE' })
          .then(function () { toast('分类已删除'); return Promise.all([loadOverview(), loadBlacklist()]); })
          .catch(function (err) { toast(err.message, true); });
        return;
      }

      var presetCard = e.target.closest('.preset-card');
      if (presetCard) {
        var pid = presetCard.getAttribute('data-preset');
        var p = state.presets.find(function (x) { return x.id === pid; });
        if (p) {
          state.visual.active_preset = p.id;
          state.visual.scheme = p.scheme;
          state.visual.vars = Object.assign({}, p.vars);
          renderVisualThemeUI();
        }
      }
    });

    $('syncDiskBtn').addEventListener('click', function () {
      apiFetch('/api/admin/articles/sync-disk', { method: 'POST', body: { overwrite: false } })
        .then(function (res) {
          toast('同步完成：新导入 ' + res.imported + ' 篇，跳过 ' + res.skipped + ' 篇');
          return Promise.all([loadOverview(), loadArticles()]);
        })
        .catch(function (err) { toast(err.message, true); });
    });

    ['artSearch', 'artDateFilter', 'artDomainFilter', 'artKindFilter'].forEach(function (id) {
      $(id).addEventListener(id === 'artSearch' ? 'input' : 'change', loadArticles);
    });
    ['topicSearch', 'topicDomainFilter', 'topicStatusFilter'].forEach(function (id) {
      $(id).addEventListener(id === 'topicSearch' ? 'input' : 'change', loadTopics);
    });

    $('btnNewArticle').addEventListener('click', function () { openArticleModal(null); });
    $('btnNewTopic').addEventListener('click', function () { openTopicModal(null); });
    $('btnNewBlacklist').addEventListener('click', function () { openBlacklistModal(null); });

    $('articleForm').addEventListener('submit', function (e) {
      e.preventDefault();
      var payload = {
        orig_date: $('artOrigDate').value,
        orig_slug: $('artOrigSlug').value,
        date: $('artDate').value,
        slug: $('artSlug').value.trim(),
        seq: $('artSeq').value ? parseInt($('artSeq').value, 10) : null,
        kind: 'jd',
        title: $('artTitle').value.trim(),
        domain: $('artDomain').value,
        subtitle: $('artSubtitle').value.trim(),
        claim: $('artClaim').value.trim(),
        source: $('artSource').value.trim(),
        author: $('artAuthor').value.trim(),
        pub_date: $('artPubDate').value.trim(),
        src_title: $('artSrcTitle').value.trim(),
        src_url: $('artSrcUrl').value.trim(),
        tags: $('artTags').value,
        read: parseInt($('artRead').value, 10) || 6,
        editor_note: $('artEditorNote').value.trim(),
        md_body: $('artMdBody').value,
        strict_quotes: $('artStrictQuotes').checked,
        skip_blacklist: $('artSkipBlacklist').checked,
      };
      apiFetch('/api/admin/articles', { method: 'POST', body: payload })
        .then(function () {
          $('articleModal').hidden = true;
          toast('文章已保存并渲染');
          return Promise.all([loadOverview(), loadArticles()]);
        })
        .catch(function (err) { toast(err.message, true); });
    });

    $('topicForm').addEventListener('submit', function (e) {
      e.preventDefault();
      var id = $('topicId').value;
      var payload = {
        domain: $('topicDomain').value,
        status: $('topicStatus').value,
        title: $('topicTitle').value.trim(),
        description: $('topicDesc').value.trim(),
        priority: parseInt($('topicPriority').value, 10) || 0,
        tags: $('topicTags').value,
      };
      var req = id
        ? apiFetch('/api/admin/themes/' + id, { method: 'PUT', body: payload })
        : apiFetch('/api/admin/themes', { method: 'POST', body: payload });
      req.then(function () {
        $('topicModal').hidden = true;
        toast('选题主题已保存');
        return Promise.all([loadOverview(), loadTopics()]);
      }).catch(function (err) { toast(err.message, true); });
    });

    $('blacklistForm').addEventListener('submit', function (e) {
      e.preventDefault();
      var payload = {
        id: $('blId').value.trim(),
        name: $('blName').value.trim(),
        keywords: $('blKeywords').value,
      };
      apiFetch('/api/admin/blacklist', { method: 'POST', body: payload })
        .then(function () {
          $('blacklistModal').hidden = true;
          toast('黑名单已保存');
          return Promise.all([loadOverview(), loadBlacklist()]);
        })
        .catch(function (err) { toast(err.message, true); });
    });

    $('colorVarsGrid').addEventListener('input', function (e) {
      var v = e.target.getAttribute('data-css-var');
      if (!v) return;
      state.visual.vars[v] = e.target.value;
      var hexEl = document.querySelector('[data-hex-for="' + v + '"]');
      if (hexEl) hexEl.textContent = e.target.value;
    });

    $('vtResetBtn').addEventListener('click', function () {
      var p = state.presets.find(function (x) { return x.id === state.visual.active_preset; }) || state.presets[0];
      if (p) {
        state.visual.scheme = p.scheme;
        state.visual.vars = Object.assign({}, p.vars);
        renderVisualThemeUI();
      }
    });

    $('promptSelector').addEventListener('change', function () {
      state.activePromptId = $('promptSelector').value;
      renderActivePrompt();
    });

    $('copyPromptBtn').addEventListener('click', function () {
      var txt = $('promptEditor').value;
      if (navigator.clipboard && navigator.clipboard.writeText) {
        navigator.clipboard.writeText(txt).then(function () { toast('已复制提示词全文'); });
      } else {
        $('promptEditor').select();
        document.execCommand('copy');
        toast('已复制提示词全文');
      }
    });

    $('savePromptBtn').addEventListener('click', function () {
      var id = state.activePromptId;
      var content = $('promptEditor').value;
      apiFetch('/api/admin/prompts/' + encodeURIComponent(id), { method: 'PUT', body: { content: content } })
        .then(function () {
          toast('提示词已保存');
          return loadPrompts();
        })
        .catch(function (err) { toast(err.message, true); });
    });

    $('visualThemeForm').addEventListener('submit', function (e) {
      e.preventDefault();
      var payload = {
        active_preset: state.visual.active_preset,
        scheme: $('vtScheme').value,
        site_title: $('vtSiteTitle').value.trim(),
        site_tagline: $('vtTagline').value.trim(),
        vars: state.visual.vars,
      };
      apiFetch('/api/admin/visual-theme', { method: 'PUT', body: payload })
        .then(function (res) {
          state.visual = res.current;
          reloadThemeStylesheet();
          toast('外观主题已保存并全站生效');
          return loadOverview();
        })
        .catch(function (err) { toast(err.message, true); });
    });
  }

  function init() {
    bindEvents();
    var urlToken = new URLSearchParams(location.search).get('token');
    var savedToken = urlToken || localStorage.getItem(TOKEN_KEY) || '';
    if (savedToken) {
      $('tokenInput').value = savedToken;
      verifyAndEnter(savedToken, true);
    }
  }

  init();
})();
