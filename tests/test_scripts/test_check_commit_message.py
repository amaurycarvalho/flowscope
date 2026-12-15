"""Testes do validador de commits usado pelo CI."""

from scripts import check_commit_message


class TestMain:
    """Valida o código de saída do CLI de commit-lint."""

    def test_titulo_e_corpo_validos(self, capsys) -> None:
        """Título Conventional Commits e footer Assisted-by passam."""
        codigo = check_commit_message.main(
            [
                "--title",
                "chore(main): release flowscope v1.8.3",
                "--body",
                "This PR was generated with Release Please.\n\n"
                "Assisted-by: release-please",
            ]
        )
        assert codigo == 0
        assert "Commit policy OK" in capsys.readouterr().out

    def test_titulo_invalido_falha(self) -> None:
        """Título fora do padrão retorna erro."""
        assert check_commit_message.main(["--title", "release 1.8.3"]) == 1

    def test_corpo_com_ferramenta_em_coauthor_falha(self) -> None:
        """Co-authored-by de agente é rejeitado no corpo do PR."""
        assert (
            check_commit_message.main(
                ["--body", "Co-authored-by: opencode <opencode@example.com>"]
            )
            == 1
        )

    def test_mensagem_com_assisted_by_passa(self) -> None:
        """Mensagem com trailer Assisted-by é aceita."""
        assert (
            check_commit_message.main(
                ["--message", "fix: ajuste\n\nAssisted-by: opencode"]
            )
            == 0
        )


class TestRange:
    """Valida a checagem de commits em um intervalo."""

    def test_ignore_merge_commits(self, monkeypatch) -> None:
        """Commit de merge não é validado."""
        monkeypatch.setattr(
            check_commit_message,
            "_git_log",
            lambda _range: [("abc1234", "Merge branch 'main' into feature")],
        )
        assert check_commit_message._validate_range("a..b", 72) == []

    def test_release_commit_com_bot_passa(self, monkeypatch) -> None:
        """Commit de release do release-please com bot coauthor é aceito."""
        message = (
            "chore(main): release flowscope v1.8.3\n\n"
            "Co-authored-by: github-actions[bot] "
            "<41898282+github-actions[bot]@users.noreply.github.com>"
        )
        monkeypatch.setattr(
            check_commit_message,
            "_git_log",
            lambda _range: [("abc1234", message)],
        )
        assert check_commit_message._validate_range("a..b", 72) == []

    def test_commit_invalido_reported(self, monkeypatch) -> None:
        """Commit fora do padrão é reportado com o sha curto."""
        monkeypatch.setattr(
            check_commit_message,
            "_git_log",
            lambda _range: [("abc1234", "ajuste sem conventional")],
        )
        erros = check_commit_message._validate_range("a..b", 72)
        assert len(erros) == 1
        assert erros[0].startswith("abc1234 ")
