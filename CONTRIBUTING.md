# Como contribuir

Obrigado pelo interesse! Issues e pull requests são bem-vindos.

## Antes de começar

- Para mudanças grandes, abra uma issue antes para combinar a abordagem.
- Leia o [`AGENTS.md`](AGENTS.md) (arquitetura, decisões e convenções) e a
  [constitution](.specify/memory/constitution.md) do projeto.
- Problemas de segurança seguem o [`SECURITY.md`](SECURITY.md), não uma issue pública.

## Ambiente de desenvolvimento

O app não tem build: roda direto com Python 3.10+.

**Linux**

```bash
sudo apt install python3-venv python3-gi gir1.2-gtk-3.0 gir1.2-appindicator3-0.1
python3 -m venv --system-site-packages .venv
.venv/bin/pip install -r requirements/dev.txt
.venv/bin/python -m pytest
```

**Windows**

```powershell
py -3 -m venv .venv
.venv\Scripts\pip install -r requirements\dev.txt -r requirements\windows.txt
.venv\Scripts\python -m pytest
```

A CI roda a suíte nas duas plataformas em todo pull request.

## Convenções

- Mensagens para o usuário (interface, notificações, erros) em português; nomes de código em
  inglês.
- O `VpnController` e tudo em `core/` não podem depender de interface gráfica; dependências
  externas entram como contratos em `core/interfaces/` com implementação em `services/`.
- Teste novo comportamento com dublês dos contratos; a interface gráfica é validada à mão.
- Commits no estilo [Conventional Commits](https://www.conventionalcommits.org/pt-br/)
  (`feat:`, `fix:`, `docs:`…), em português.
- Atualize o `CHANGELOG.md` (seção "Não lançado") e, se mudar o uso, o `README.md`.
- `windows/vpn-helper.ps1` roda como administrador: trate toda entrada como não confiável e
  mantenha o arquivo em ASCII.

Features maiores usam o fluxo do Spec Kit (`specs/`), mas isso não é obrigatório para
contribuições externas.

## Publicar uma versão (mantenedores)

1. Atualize `core/version.py` e mova as entradas de "Não lançado" para uma nova seção no
   `CHANGELOG.md`.
2. Faça commit na `main` e crie a tag: `git tag v1.2.3 && git push origin main v1.2.3`.
3. A pipeline [`release.yml`](.github/workflows/release.yml) roda a CI, monta os arquivos com
   `tools/build_release.py` e publica a release com os instaladores já apontando para a nova
   versão.

Para conferir localmente antes (precisa de `7z` no PATH):
`python3 tools/build_release.py v1.2.3 --ref HEAD --repository SamuelGFDias/OpenFortVPN-gui`.
