import { useMutation } from '@tanstack/react-query';
import { useState } from 'react';
import { ScrollView, TextInput, View } from 'react-native';

import { toast } from '@/components/toast';
import { Button, Chip, Header, inputStyle, Notice, Screen, Text } from '@/components/ui';
import { api, errorText } from '@/lib/api';
import { goBack } from '@/lib/nav';
import { resetProfileData } from '@/lib/queries';
import { space, useTheme } from '@/theme';

export default function Account() {
  const t = useTheme();
  const [mode, setMode] = useState<'register' | 'login'>('register'), [email, setEmail] = useState(''), [password, setPassword] = useState('');
  const go = useMutation({
    mutationFn: () => (mode === 'login' ? api.login : api.register)(email.trim(), password),
    onSuccess: () => { void resetProfileData(); toast(mode === 'login' ? 'Вы вошли' : 'Аккаунт создан'); goBack(); },
  });
  const reg = mode === 'register';
  return (
    <Screen>
      <Header title="Аккаунт" back="x" onBack={goBack} />
      <ScrollView contentContainerStyle={{ padding: space.l, gap: space.m }} keyboardShouldPersistTaps="handled">
        <View style={{ flexDirection: 'row', gap: space.s }}>
          <Chip title="Создать" active={reg} onPress={() => { setMode('register'); go.reset(); }} />
          <Chip title="Войти" active={!reg} onPress={() => { setMode('login'); go.reset(); }} />
        </View>
        <Text tone="ink2">{reg ? 'История с этого устройства сохранится в аккаунте.' : 'Решения с этого устройства добавятся в ваш аккаунт.'}</Text>
        <TextInput value={email} onChangeText={setEmail} placeholder="Почта" placeholderTextColor={t.ink3} accessibilityLabel="Почта" autoCapitalize="none" autoCorrect={false} keyboardType="email-address" autoComplete="email" style={inputStyle(t)} />
        <TextInput value={password} onChangeText={setPassword} placeholder={reg ? 'Пароль, не короче 8 символов' : 'Пароль'} placeholderTextColor={t.ink3} accessibilityLabel="Пароль" secureTextEntry autoCapitalize="none" autoComplete={reg ? 'new-password' : 'current-password'} onSubmitEditing={() => email && password && go.mutate()} style={inputStyle(t)} />
        {go.isError ? <Notice tone="danger">{errorText(go.error)}</Notice> : null}
        <Button title={reg ? 'Создать аккаунт' : 'Войти'} loading={go.isPending} disabled={!email.includes('@') || password.length < (reg ? 8 : 1)} onPress={() => go.mutate()} />
      </ScrollView>
    </Screen>
  );
}
