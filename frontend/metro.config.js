const path = require('node:path');
const { getDefaultConfig } = require('expo/metro-config');

const config = getDefaultConfig(__dirname);

// mathjax-full узнаёт свою версию через eval('require') и __dirname — вне Node это падает при запуске.
config.resolver.resolveRequest = (context, name, platform) => {
  if (name.endsWith('components/version.js') && context.originModulePath.includes('mathjax-full')) {
    return { type: 'sourceFile', filePath: path.join(__dirname, 'src/lib/mathjax-version.ts') };
  }
  return context.resolveRequest(context, name, platform);
};

module.exports = config;
