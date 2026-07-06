// single-use websocket client — opens a new ws per message, streams response, closes on done/error
export const invoke = (options) => {
  const {
    wsBaseUrl,
    sessionId,
    text,
    context = {},
    mobile = '',
    onToken = () => {},
    onDone = () => {},
    onError = () => {},
    onAuthError = () => {},
    onClose = () => {},
    getIdToken,
  } = options;

  getIdToken()
    .then((idToken) => {
      if (!idToken || typeof idToken !== 'string') {
        onAuthError('No valid session token. Please log in again.');
        return;
      }

      const sep = wsBaseUrl.indexOf('?') >= 0 ? '&' : '?';
      const wsUrl = wsBaseUrl + sep + 'token=' + encodeURIComponent(idToken);

      let ws;
      try {
        ws = new WebSocket(wsUrl);
      } catch (err) {
        onError('WebSocket error: ' + err.message);
        return;
      }

      ws.onopen = () => {
        const payload = {
          prompt: text,
          session_id: sessionId,
          auth_token: idToken,
          context: context || {},
        };
        const legacyMobile = mobile || context.mobile_number || context.mobile || '';
        if (legacyMobile) payload.mobile_number = legacyMobile;
        ws.send(JSON.stringify(payload));
      };

      ws.onmessage = (evt) => {
        let msg;
        try {
          msg = JSON.parse(evt.data);
        } catch (_) {
          return;
        }

        if (msg.type === 'token') {
          onToken(msg.token || '');
        } else if (msg.type === 'done') {
          onDone(msg.metadata || {});
          ws.close();
        } else if (msg.type === 'error') {
          onError(msg.error || 'Unknown server error');
          ws.close();
        }
      };

      ws.onerror = () => {
        onError('Connection error. Please try again.');
      };

      ws.onclose = () => {
        onClose();
      };
    })
    .catch(() => {
      onAuthError('Authentication failed. Please log in again.');
    });
};
