// ESLint (v8, .eslintrc format to match the pinned eslint@8 in devDependencies).
// The TypeScript recommended set is enabled at warn level for the two rules
// with known existing debt (explicit any, unused vars): the goal is a
// runnable lint gate that surfaces debt without a big-bang cleanup.
// Tighten to error as the debt is paid down.
module.exports = {
  root: true,
  env: { browser: true, es2022: true },
  parser: '@typescript-eslint/parser',
  parserOptions: { ecmaVersion: 2022, sourceType: 'module' },
  plugins: ['@typescript-eslint'],
  extends: ['eslint:recommended', 'plugin:@typescript-eslint/recommended'],
  ignorePatterns: ['dist', 'node_modules'],
  rules: {
    '@typescript-eslint/no-explicit-any': 'warn',
    '@typescript-eslint/no-unused-vars': ['warn', { argsIgnorePattern: '^_' }],
    'no-unused-vars': 'off',
  },
};
