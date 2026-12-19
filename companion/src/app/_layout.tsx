import { Slot } from 'expo-router';
import { StatusBar } from 'expo-status-bar';
import { SafeAreaProvider } from 'react-native-safe-area-context';
import { ActivityIndicator, View } from 'react-native';
import { useFonts } from 'expo-font';
import { Inter_400Regular } from '@expo-google-fonts/inter/400Regular';
import { Inter_600SemiBold } from '@expo-google-fonts/inter/600SemiBold';
import { Inter_700Bold } from '@expo-google-fonts/inter/700Bold';
import { AppProvider, useApp } from '../store/context';
import { Shell } from '../components/shell';

function Root() {
  const { dark, colors, ready } = useApp();
  const [fontsLoaded, fontError] = useFonts({Inter_400Regular,Inter_600SemiBold,Inter_700Bold});
  if ((!fontsLoaded && !fontError) || !ready) {
    return <View style={{flex:1,justifyContent:'center',alignItems:'center',backgroundColor:colors.background}}><ActivityIndicator color={colors.accent}/></View>;
  }
  return <><StatusBar style={dark?'light':'dark'}/><Shell><Slot/></Shell></>;
}
export default function Layout() {
  return <SafeAreaProvider><AppProvider><Root/></AppProvider></SafeAreaProvider>;
}
