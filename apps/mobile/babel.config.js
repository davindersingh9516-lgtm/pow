module.exports = function (api) {
  api.cache(true);
  return {
    presets: ['babel-preset-expo'],
    // react-native-reanimated v4 delegates its worklet transform to this package;
    // it must be the LAST plugin (react-native-reanimated docs).
    plugins: ['react-native-worklets/plugin'],
  };
};
