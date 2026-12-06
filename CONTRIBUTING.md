# Contributing Guide — TaskFlow

## Development Workflow
1. Create a feature branch from `main`.
2. Follow the modular monolith layering (`models`, `selectors`, `services`, `permissions`, `serializers`, `views`, `tasks`).
3. Write unit and integration tests for all new features and authorization rules.
4. Ensure linters and test suites pass before committing:
   - Backend: `pytest`, `ruff check .`
   - Frontend: `npm run lint`, `npm run test`, `npm run build`
5. Keep commits focused and descriptive.
