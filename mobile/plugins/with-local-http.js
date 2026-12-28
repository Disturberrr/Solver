const { mkdirSync, writeFileSync } = require('node:fs');
const { join } = require('node:path');
const { AndroidConfig, withAndroidManifest, withDangerousMod } = require(require.resolve('expo/config-plugins', { paths: [process.cwd(), join(__dirname, '../../frontend')] }));

/**
 * Тестовая сборка с сервером в домашней сети: Android запрещает HTTP, поэтому разрешаем его
 * только для узла из EXPO_PUBLIC_API_URL. При HTTPS-адресе плагин ничего не меняет.
 */
module.exports = function withLocalHttp(config) {
  const url = process.env.EXPO_PUBLIC_API_URL;
  if (!url?.startsWith('http://')) return config;
  const host = new URL(url).hostname;
  config = withDangerousMod(config, ['android', (c) => {
    const dir = join(c.modRequest.platformProjectRoot, 'app/src/main/res/xml');
    mkdirSync(dir, { recursive: true });
    writeFileSync(join(dir, 'network_security_config.xml'), `<?xml version="1.0" encoding="utf-8"?>
<network-security-config>
  <domain-config cleartextTrafficPermitted="true">
    <domain includeSubdomains="false">${host}</domain>
  </domain-config>
</network-security-config>
`);
    return c;
  }]);
  return withAndroidManifest(config, (c) => {
    AndroidConfig.Manifest.getMainApplicationOrThrow(c.modResults).$['android:networkSecurityConfig'] = '@xml/network_security_config';
    return c;
  });
};
