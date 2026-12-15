"""Testes da validação de Conventional Commits e trailers."""

from scripts.conventional_commits import (
    parse_message,
    validate_message,
    validate_trailers,
)

GITHUB_ACTIONS_BOT = (
    "github-actions[bot] "
    "<41898282+github-actions[bot]@users.noreply.github.com>"
)


class TestConventionalCommit:
    """Valida o parsing e as regras de assunto Conventional Commits."""

    def test_assunto_valido(self) -> None:
        """Assunto no formato tipo(escopo): descrição é aceito."""
        assert validate_message("feat(release): adicionar fluxo") == []

    def test_assunto_invalido(self) -> None:
        """Assunto fora do padrão é rejeitado."""
        erros = validate_message("adicionar fluxo")
        assert any("Conventional Commits" in erro for erro in erros)

    def test_tipo_nao_suportado(self) -> None:
        """Tipo fora da lista permitida é rejeitado."""
        erros = validate_message("foo: algo")
        assert any("unsupported commit type" in erro for erro in erros)

    def test_subject_longo(self) -> None:
        """Assunto acima do limite é rejeitado."""
        erros = validate_message("feat: " + "a" * 80)
        assert any("maximum is 72" in erro for erro in erros)

    def test_release_please_com_prefixo_v(self) -> None:
        """Título padrão do release-please com v é reconhecido como release."""
        commit = parse_message("chore(main): release flowscope v1.8.3")
        assert commit.is_release
        assert commit.release_version == "1.8.3"

    def test_release_please_sem_prefixo_v(self) -> None:
        """Título padrão do release-please sem v também é reconhecido."""
        commit = parse_message("chore(main): release flowscope 1.8.3")
        assert commit.is_release
        assert validate_message(commit.subject) == []


class TestTrailers:
    """Valida a política de Co-authored-by e Assisted-by."""

    def test_coauthor_humano_aceito(self) -> None:
        """Co-authored-by de humano é permitido."""
        trailers = {"Co-authored-by": ("Amaury Carvalho <amaury@example.com>",)}
        assert validate_trailers(trailers) == []

    def test_coauthor_ferramenta_rejeitado(self) -> None:
        """Co-authored-by de ferramenta ou agente é rejeitado."""
        trailers = {"Co-authored-by": ("opencode <opencode@example.com>",)}
        erros = validate_trailers(trailers)
        assert any("Assisted-by" in erro for erro in erros)

    def test_assisted_by_aceito(self) -> None:
        """Assisted-by identifica ferramenta ou agente."""
        assert validate_message("fix: ajuste\n\nAssisted-by: opencode") == []

    def test_bot_coauthor_aceito_apenas_em_release(self) -> None:
        """Bot coauthor é ignorado somente em commit de release."""
        release = (
            "chore(main): release flowscope v1.8.3\n\n"
            f"Co-authored-by: {GITHUB_ACTIONS_BOT}"
        )
        normal = f"fix: ajuste\n\nCo-authored-by: {GITHUB_ACTIONS_BOT}"
        assert validate_message(release) == []
        erros = validate_message(normal)
        assert any("human coauthors" in erro for erro in erros)
