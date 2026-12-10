// 역할: JS와 JSX의 변수 사용과 React 훅 규칙을 검사한다. 수업 외 추가 도구인 ESLint의 입력 설정이다.
import react from 'eslint-plugin-react'
import hooks from 'eslint-plugin-react-hooks'

export default [
  { ignores: ['dist/**', 'node_modules/**', '.npm-cache/**'] },
  {
    files: ['**/*.{js,jsx}'],
    languageOptions: {
      ecmaVersion: 'latest', sourceType: 'module',
      parserOptions: { ecmaFeatures: { jsx: true } },
      globals: { window: 'readonly', document: 'readonly', fetch: 'readonly', Event: 'readonly', FormData: 'readonly' },
    },
    plugins: { react, 'react-hooks': hooks },
    rules: {
      'no-undef': 'error',
      'no-unused-vars': ['error', { argsIgnorePattern: '^_' }],
      'react/jsx-uses-vars': 'error',
      ...hooks.configs.recommended.rules,
    },
  },
]
