/** @type {import('@capacitor/cli').CapacitorConfig} */
const config = {
  appId: 'ru.nikita.finance',
  appName: 'Мои Финансы',
  webDir: 'www',
  server: {
    url: 'https://nikita-andre-ru.github.io/finance-app/',
    cleartext: false
  },
  plugins: {
    SplashScreen: {
      launchShowDuration: 0
    }
  }
};

module.exports = config;
