/* 딱말해 — 해지·거절 문장 조립기 순수 로직 (문장 조립만 담당, DOM 없음) */
(function (root) {
  "use strict";

  function clean(s) {
    return String(s == null ? "" : s).replace(/\s+/g, " ").trim();
  }

  function stripEndDot(s) {
    return s.replace(/[.\u3002]+$/, "");
  }

  function fillTokens(tpl, map) {
    return String(tpl || "").replace(/\{(\w+)\}/g, function (m, k) {
      return Object.prototype.hasOwnProperty.call(map, k) ? map[k] : m;
    });
  }

  function getSituation(page, id) {
    for (var i = 0; i < page.situations.length; i++) {
      if (page.situations[i].id === id) return page.situations[i];
    }
    return page.situations[0];
  }

  function getTone(data, id) {
    for (var i = 0; i < data.tones.length; i++) {
      if (data.tones[i].id === id) return data.tones[i];
    }
    return data.tones[0];
  }

  function compose(layout, parts) {
    if (layout === "letter") {
      return [parts.greet, parts.core, parts.detail, parts.extra, parts.closer, parts.sign]
        .filter(Boolean)
        .join("\n\n");
    }
    if (layout === "script") {
      return [parts.greet, parts.core, parts.detail, parts.extra, parts.closer]
        .filter(Boolean)
        .join(" ");
    }
    // message (sms / dm)
    var lines = [];
    lines.push([parts.greet, parts.core].filter(Boolean).join(" "));
    var second = [parts.detail, parts.extra, parts.closer].filter(Boolean).join(" ");
    if (second) lines.push(second);
    if (parts.sign) lines.push(parts.sign);
    return lines.join("\n");
  }

  function countChars(s) {
    return String(s || "").replace(/\r?\n/g, "").length;
  }

  /**
   * 문장 3안을 만든다.
   * @param data  #say-data 의 JSON (kind === "builder")
   * @param opts  {situation, tone, channel, svc, detail, me}
   */
  function build(data, opts) {
    opts = opts || {};
    var page = data.page;
    var sit = getSituation(page, opts.situation);
    var tone = getTone(data, opts.tone).id;
    var channelId = data.channelOrder.indexOf(opts.channel) >= 0 ? opts.channel : data.channelOrder[0];
    var ch = page.channels[channelId];
    var common = data.channelCommon[channelId];
    var casualTones = page.casualTones || [];
    var isCasual = casualTones.indexOf(tone) >= 0;
    var signDef = isCasual ? data.signCasual[channelId] : data.signDefault[channelId];
    var greetSet = (!isCasual && ch.greetFormal) ? ch.greetFormal : ch.greet;

    var svc = clean(opts.svc);
    var detail = clean(opts.detail);
    var me = clean(opts.me);

    var greet = fillTokens(svc ? greetSet[0] : greetSet[1], { svc: svc });
    var detailSentence = detail ? page.detailLabel + ": " + stripEndDot(detail) + "." : "";
    var closer = ((page.closes || {})[channelId] || {})[tone] || "";
    var signText = me ? fillTokens(signDef.with || "", { me: me }) : (signDef.without || "");
    var subject = channelId === "email" ? "[" + (svc || page.emailTag) + "] " + sit.subject : "";

    var core = sit.core[tone];
    // 기본 = core.main + closer / 짧게 = core.short (마무리 문장 없음) / 한 번 더 확인 = core.main + core.addon
    var defs = [
      { key: "main", name: "기본", text: core.main, extra: "", closer: closer },
      { key: "short", name: "짧게", text: core.short, extra: "", closer: "" },
      { key: "addon", name: "한 번 더 확인", text: core.main, extra: core.addon, closer: "" }
    ];

    var variants = defs.map(function (d) {
      var body = compose(common.layout, {
        greet: greet,
        core: d.text,
        detail: detailSentence,
        extra: d.extra,
        closer: d.closer,
        sign: signText
      });
      return {
        key: d.key,
        name: d.name,
        subject: subject,
        body: body,
        chars: countChars(body),
        subjectChars: subject ? subject.length : 0
      };
    });

    return {
      situationId: sit.id,
      situationLabel: sit.label,
      situationDesc: sit.desc,
      tone: tone,
      toneLabel: getTone(data, tone).label,
      channel: channelId,
      channelLabel: ch.label,
      hint: ch.hint,
      detailLabel: page.detailLabel,
      variants: variants,
      checklist: sit.checklist.slice()
    };
  }

  /** 모든 상황×톤×채널×변형을 한 번에 (테스트·검증용) */
  function buildAll(data, opts) {
    opts = opts || {};
    var out = [];
    var page = data.page;
    page.situations.forEach(function (sit) {
      data.tones.forEach(function (tone) {
        data.channelOrder.forEach(function (ch) {
          var res = build(data, Object.assign({}, opts, {
            situation: sit.id, tone: tone.id, channel: ch
          }));
          res.variants.forEach(function (v) {
            out.push({
              situation: sit.id, tone: tone.id, channel: ch, key: v.key,
              name: v.name, subject: v.subject, body: v.body,
              chars: v.chars, subjectChars: v.subjectChars
            });
          });
        });
      });
    });
    return out;
  }

  var api = { build: build, buildAll: buildAll, countChars: countChars };
  if (typeof module !== "undefined" && module.exports) module.exports = api;
  root.SayBuilder = api;
})(typeof window !== "undefined" ? window : globalThis);
