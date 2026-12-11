import React from 'react';

/** Static login atmosphere — no looping motion / blur for enterprise performance. */
const LoginWaves: React.FC = () => (
  <div className="login-waves" aria-hidden="true">
    <div
      className="absolute inset-0"
      style={{
        background:
          'radial-gradient(ellipse 60% 50% at 20% 0%, rgba(94, 200, 242, 0.08), transparent 55%), radial-gradient(ellipse 50% 40% at 90% 80%, rgba(155, 139, 212, 0.08), transparent 60%), #040508',
      }}
    />
    <div className="login-waves__vignette" />
  </div>
);

export default LoginWaves;
