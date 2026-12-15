'use strict';

(() => {
  const id = 'G-NK8QV6XL6F';
  const notice = document.getElementById('da-consent');
  const settings = document.getElementById('da-settings');
  const accept = document.getElementById('da-accept');
  const reject = document.getElementById('da-reject');
  if (!notice || !settings || !accept || !reject || window['da-' + id]) return;
  window['da-' + id] = true;

  const preferenceKey = 'da-medicao-v1';
  const campaignKey = 'da-origem-v1';
  const life = 180 * 86400000;
  const channels = {
    google_cpc: ['google', 'cpc'],
    meta_pago: ['meta', 'paid_social'],
    bing_cpc: ['bing', 'cpc'],
    validacao: ['teste', 'qa'],
    sem_marcacao: []
  };
  const knownChannel = value => Object.hasOwn(channels, value);
  const validCode = value => /^(?:paulista_teste_\d{2}|da_\d{2,4}|da_qa)$/.test(value);
  function read(storage, key) {
    try { return JSON.parse(window[storage].getItem(key)); } catch { return null; }
  }
  function save(storage, key, value) {
    try {
      if (value) window[storage].setItem(key, JSON.stringify(value));
      else window[storage].removeItem(key);
    } catch { /* O atendimento independe do armazenamento. */ }
  }
  function preference() {
    const choice = read('localStorage', preferenceKey);
    return choice && choice.until > Date.now() ? choice.allow : null;
  }
  function attribution() {
    const params = new URLSearchParams(location.search);
    const source = (params.get('utm_source') || '').toLowerCase();
    const medium = (params.get('utm_medium') || '').toLowerCase();
    const code = (params.get('utm_campaign') || '').toLowerCase();
    let channel = 'sem_marcacao';
    if (source === 'teste' && medium === 'qa' && code === 'da_qa') channel = 'validacao';
    else if (['gclid', 'gbraid', 'wbraid'].some(k => params.get(k)) ||
      (source === 'google' && /^(cpc|ppc|paid_search)$/.test(medium))) channel = 'google_cpc';
    else if (/^(facebook|instagram|meta|fb|ig)$/.test(source) &&
      /^(cpc|paid|paid_social|paidsocial)$/.test(medium)) channel = 'meta_pago';
    else if (source === 'bing' && medium === 'cpc') channel = 'bing_cpc';
    // O site envia no-referrer até nos links internos. Manter apenas os códigos na aba.
    else if (!source && !medium && !code) {
      const last = read('sessionStorage', campaignKey);
      if (last && Date.now() - last.at < 1800000 && knownChannel(last.channel) &&
        (validCode(last.code) || last.code === 'sem_codigo')) return last;
    }
    return {channel, code: validCode(code) ? code : 'sem_codigo'};
  }

  let active = false;
  let context;
  function gtag() { window.dataLayer.push(arguments); }
  function start() {
    if (active || location.hostname !== 'www.dentearte.com.br') return;
    const {channel, code} = attribution();
    save('sessionStorage', campaignKey, {channel, code, at: Date.now()});
    const [source, medium] = channels[channel];
    context = {canal_entrada: channel, campanha_site: code};
    active = true;
    window['ga-disable-' + id] = false;
    window.dataLayer = window.dataLayer || [];
    window.gtag = gtag;
    gtag('consent', 'default', {
      analytics_storage: 'granted', ad_storage: 'denied',
      ad_user_data: 'denied', ad_personalization: 'denied'
    });
    const config = {
      send_page_view: false, allow_google_signals: false, allow_ad_personalization_signals: false,
      page_location: location.origin + '/', page_referrer: '', page_title: 'DenteArte',
      cookie_domain: location.hostname, cookie_expires: life / 1000, cookie_update: false
    };
    if (source) Object.assign(config, {campaign_source: source, campaign_medium: medium, campaign_name: code});
    // Aplicar antes da inicialização automática da tag, inclusive na primeira visita.
    gtag('set', config);
    gtag('js', new Date());
    gtag('config', id, config);
    gtag('event', 'page_view', {send_to: id, ...context});
    const script = document.createElement('script');
    script.async = true;
    script.src = 'https://www.googletagmanager.com/gtag/js?id=' + id;
    script.referrerPolicy = 'no-referrer';
    document.head.append(script);
  }

  function stop() {
    active = false;
    window['ga-disable-' + id] = true;
    save('sessionStorage', campaignKey, null);
    for (const key of ['_ga', '_ga_' + id.slice(2)]) {
      try {
        document.cookie = key + '=; Max-Age=0; Path=/; Domain=' + location.hostname + '; Secure; SameSite=Lax';
      } catch { /* O navegador pode bloquear cookies. */ }
    }
  }
  function choose(allow) {
    const wasActive = active;
    notice.hidden = true;
    save('localStorage', preferenceKey, {allow, until: Date.now() + life});
    if (allow) start();
    else {
      stop();
      if (wasActive) location.reload();
    }
  }
  settings.hidden = false;
  settings.addEventListener('click', () => {
    notice.hidden = false;
    notice.focus();
  });
  reject.addEventListener('click', () => choose(false));
  accept.addEventListener('click', () => choose(true));
  window.addEventListener('storage', event => {
    if (event.key !== preferenceKey && event.key !== null) return;
    if (preference() !== true && active) { stop(); location.reload(); }
    else if (preference() === true && !active) location.reload();
  });
  const initial = preference();
  notice.hidden = initial === true || initial === false;
  if (initial === true) start();
  window.addEventListener('pageshow', event => {
    if (event.persisted && active && preference() !== true) { stop(); location.reload(); }
  });

  // O link do formulário é recriado quando o visitante edita a mensagem.
  // Nunca incluir href, texto, campos de contato ou tratamento nos eventos.
  function measure(event) {
    if (!active || !event.isTrusted || event.defaultPrevented) return;
    if (event.type === 'auxclick' ? event.button !== 1 : event.button !== 0) return;
    const link = event.target.closest('a[href^="https://wa.me/"]');
    if (!link || !/^\/\d{10,15}\/?$/.test(link.pathname)) return;
    const position = link.matches('.whatsapp-shortcut') ? 'atalho'
      : link.closest('#booking-channels') ? 'formulario'
      : link.closest('footer') ? 'rodape' : 'contato';
    gtag('event', 'whatsapp_click', {send_to: id, ...context, posicao_whatsapp: position});
  }
  document.addEventListener('click', measure);
  document.addEventListener('auxclick', measure);
})();
