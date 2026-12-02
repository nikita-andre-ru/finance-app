/** @type {import('@capacitor/cli').CapacitorConfig} */
const config = {
  appId: 'ru.nikita.finance',
  appName: 'Мои Финансы',
  webDir: 'www',
  plugins: {
    SplashScreen: {
      launchShowDuration: 0
    }
  }
};

module.exports = config;
