# Rh-inteligente
Projeto de desenvolvimento para uma plataforma de recrutamento on-line para[Auto-viação](https://viacaosaojose.com.br/).

## Tecnologias

- **Back-end:** [Django](https://www.djangoproject.com/) (Python).
- **Front-end:** HTML, CSS e JavaScript.
- **Estilização:** [Tailwind CSS](https://tailwindcss.com/) e [Animate.css](https://animate.style/).
- **Banco de dados local:** SQLite.

## Requisitos

- Python 3.12 ou superior.
- Git, para clonar o repositório.

O Tailwind CSS usado nas páginas é carregado pelo CDN; não é necessário instalar Node.js/npm para executar o projeto localmente.

## Instalação e execução

Os comandos abaixo devem ser executados a partir da raiz do repositório (a pasta que contém `README.md` e a pasta `rh-smart`). O ambiente virtual e as dependências são instalados na máquina local.

### Windows (PowerShell)

1. Clone o repositório e entre na pasta do projeto:

   ```powershell
   git clone https://github.com/hiagosoares07/rh-inteligente.git
   cd rh-inteligente
   ```

   Se o projeto já estiver clonado, apenas abra o PowerShell na raiz do repositório.

2. Crie o ambiente virtual se necessário e ative-o:

   ```powershell
   if (-not (Test-Path .\venv\Scripts\python.exe)) { py -3 -m venv venv }
   .\venv\Scripts\Activate.ps1
   ```

   Caso o PowerShell bloqueie a ativação do ambiente, permita scripts apenas na sessão atual e tente novamente:

   ```powershell
   Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
   .\venv\Scripts\Activate.ps1
   ```

3. Instale as dependências:

   ```powershell
   python -m pip install --upgrade pip
   python -m pip install -r requirements.txt
   ```

4. Crie o arquivo `.env` local a partir do exemplo:

   ```powershell
   Copy-Item .env.example .env
   ```

   Gere uma chave secreta:

   ```powershell
   python -c "from django.core.management.utils import get_random_secret_key; print(get_random_secret_key())"
   ```

   Copie o valor gerado e edite `.env`, preenchendo `SECRET_KEY`. Para desenvolvimento local, `ALLOWED_HOSTS=127.0.0.1,localhost` é suficiente.

5. Aplique as migrações e inicie o servidor:

   ```powershell
   python rh-smart\manage.py migrate
   python rh-smart\manage.py runserver
   ```

6. Abra <http://127.0.0.1:8000/> no navegador. Para acessar a área de administração, crie um usuário administrador:

   ```powershell
   python rh-smart\manage.py createsuperuser
   ```

A navbar e a sidebar das duas visões reutilizam os templates em `altius/templates/components/shared/`; o modo define quais opções são exibidas, enquanto a aparência comum é mantida em `altius/static/css/shared-components.css`.

### Linux, macOS e outros Unix-like (Bash)

1. Clone o repositório e entre na pasta do projeto:

   ```bash
   git clone https://github.com/hiagosoares07/rh-inteligente.git
   cd rh-inteligente
   ```

   Se o projeto já estiver clonado, apenas abra um terminal na raiz do repositório.

2. Crie o ambiente virtual se necessário e ative-o:

   ```bash
   [ -d venv ] || python3 -m venv venv
   source venv/bin/activate
   ```

3. Instale as dependências:

   ```bash
   python -m pip install --upgrade pip
   python -m pip install -r requirements.txt
   ```

4. Crie o arquivo `.env` local a partir do exemplo:

   ```bash
   cp .env.example .env
   ```

   Gere uma chave secreta:

   ```bash
   python -c 'from django.core.management.utils import get_random_secret_key; print(get_random_secret_key())'
   ```

   Copie o valor gerado e edite `.env`, preenchendo `SECRET_KEY`. Para desenvolvimento local, `ALLOWED_HOSTS=127.0.0.1,localhost` é suficiente.

5. Aplique as migrações e inicie o servidor:

   ```bash
   python rh-smart/manage.py migrate
   python rh-smart/manage.py runserver
   ```

6. Abra <http://127.0.0.1:8000/> no navegador. Para acessar a área de administração, crie um usuário administrador:

   ```bash
   python rh-smart/manage.py createsuperuser
   ```

## Testes

Com o ambiente virtual ativado, execute a suíte de testes:

```bash
python rh-smart/manage.py test candidates accounts vacancies
```

Para verificar a configuração do projeto:

```bash
python rh-smart/manage.py check
```

## Configuração de autenticação e Gmail

Copie `.env.example` para `.env` e gere uma chave secreta própria:

```powershell
python -c "from django.core.management.utils import get_random_secret_key; print(get_random_secret_key())"
```

Preencha `SECRET_KEY` e `ALLOWED_HOSTS`. Para SMTP, configure `EMAIL_BACKEND`,
`EMAIL_HOST`, `EMAIL_PORT`, `EMAIL_HOST_USER`, `EMAIL_HOST_PASSWORD`,
`EMAIL_USE_TLS` e `DEFAULT_FROM_EMAIL`. Durante desenvolvimento, o backend
console não envia e-mails externos e apenas mostra a mensagem no terminal.

### Gmail corporativo: configuração local pronta

O `.env.example` usa `empresa.example` apenas como domínio reservado de exemplo.
Ao copiar para `.env`, troque `empresa.example` pelo domínio Workspace real da
empresa (por exemplo, `empresa.com.br`) e substitua `SECRET_KEY`. Não use o
domínio demonstrativo em produção.

Para conectar uma caixa compartilhada dedicada, como
`curriculos@empresa.com.br`:

1. No Google Workspace, crie/autorize a caixa de recrutamento e confirme com o
   administrador que a conta pode usar aplicativos OAuth internos.
2. No Google Cloud Console, crie um projeto e habilite **Gmail API**.
3. Configure a tela de consentimento para uso interno da organização Workspace.
   Em contas externas ou para uso público, o escopo `gmail.readonly` pode exigir
   verificação adicional do Google.
4. Crie **um OAuth Client ID tipo Web** e cadastre os dois redirect URIs:

   ```text
   http://127.0.0.1:8000/conta/google/callback/
   http://127.0.0.1:8000/candidates/gmail/callback/
   ```

5. Cole o Client ID e Client Secret em `GOOGLE_CLIENT_ID` e
   `GOOGLE_CLIENT_SECRET` no `.env`. `GMAIL_CLIENT_ID` e
   `GMAIL_CLIENT_SECRET` usam esses mesmos valores por padrão. O domínio
   conectado precisa estar em `GOOGLE_AUTHORIZED_DOMAINS`.
6. Rode o servidor, entre com usuário recrutador aprovado, abra
   **Conectar Gmail**, autorize a caixa corporativa e importe os currículos.

No deploy, cadastre os mesmos callbacks usando o domínio público HTTPS e ajuste
`GMAIL_REDIRECT_URI`. Não habilite callbacks HTTP públicos.

A integração solicita somente leitura (`gmail.readonly`), limita a consulta à
caixa de entrada, permite um filtro Gmail, registra o endereço obtido da conta
conectada, importa PDF/DOCX e ignora hashes já importados. Os tokens OAuth são
criptografados usando `SECRET_KEY`; faça backup seguro dela. Rotacionar essa
chave invalida tokens armazenados e exige desconectar/reconectar as integrações.

## Criação de usuário administrador

```powershell
python rh-smart\manage.py createsuperuser
```

Os grupos `Administrador`, `Recrutador` e `Visualizador` são criados durante a
migração. Solicitações de acesso podem ser aprovadas no Django Admin em
`/admin/candidates/accessrequest/`.

## Google Workspace

No Google Cloud Console, crie credenciais OAuth Web e adicione:

```text
http://127.0.0.1:8000/conta/google/callback/
```

Preencha `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET` e
`GOOGLE_AUTHORIZED_DOMAINS=empresa.com.br,grupoempresa.com.br`.
O login Google só aceita um usuário já aprovado no sistema.

## Microsoft 365

Crie um registro de aplicativo Microsoft Entra ID. Configure o redirect URI
`http://127.0.0.1:8000/candidates/microsoft/callback/` e conceda as permissões
delegadas `Mail.Read`, `offline_access` e `User.Read`. Preencha
`MICROSOFT_CLIENT_ID`, `MICROSOFT_CLIENT_SECRET`, `MICROSOFT_TENANT_ID` e
`MICROSOFT_REDIRECT_URI`.

## Produção mínima

- Use HTTPS e defina `DEBUG=False`.
- Defina `SESSION_COOKIE_SECURE=True`, `CSRF_COOKIE_SECURE=True` e
  `SECURE_SSL_REDIRECT=True`.
- Configure `ALLOWED_HOSTS` com os domínios reais.
- Use um servidor WSGI e proxy reverso para HTTPS.
- Faça backup diário do banco SQLite e da pasta `rh-smart/private`.
- Rotacione `SECRET_KEY`, tokens OAuth e segredos SMTP quando houver suspeita
  de exposição.
- Revogue credenciais antigas no Google Cloud, Microsoft Entra e provedores SMTP.

## LGPD

O projeto coleta dados fornecidos em currículos para triagem interna. A origem
aparece no detalhe do candidato e os dados extraídos podem ser editados.
Arquivamento e exclusão administrativa estão disponíveis. A exclusão exige
confirmação e gera registro seguro de auditoria. Esta implementação não
substitui revisão jurídica e não declara conformidade automática.
