from __future__ import annotations

from decimal import Decimal

import pytest

from flowscope.infrastructure.persistence.decimals import (
    DecimalCodec,
    DecimalFieldSpec,
    DecimalInventory,
    DecimalStrategy,
    INT64_MAX,
    INT64_MIN,
    HybridDecimal,
    canonical_text,
    decode_hybrid,
    decode_integer,
    encode_hybrid,
    encode_integer,
    hybrid_is_consistent,
    literal_text,
    parse_text,
    round_decimal,
)
from flowscope.infrastructure.persistence.errors import PersistenceDecimalError


class TestIntegerEscalado:
    @pytest.mark.parametrize(
        ("valor", "escala", "esperado"),
        [
            ("28.50", 2, 2850),
            ("0", 2, 0),
            ("-0.00", 2, 0),
            ("-1.25", 2, -125),
            ("1E+3", 2, 100000),
            ("1234567890123.45", 2, 123456789012345),
            (7, 0, 7),
        ],
    )
    def test_ida_e_volta_exata(self, valor, escala, esperado):
        inteiro = encode_integer(valor, escala)
        assert inteiro == esperado
        assert decode_integer(inteiro, escala) == Decimal(str(valor))

    def test_limites_de_64_bits_aceitos(self):
        assert encode_integer(str(INT64_MAX), 0) == INT64_MAX
        assert encode_integer(str(INT64_MIN), 0) == INT64_MIN

    def test_escala_excedida_falha_sem_arredondar(self):
        with pytest.raises(PersistenceDecimalError):
            encode_integer("1.234", 2)
        with pytest.raises(PersistenceDecimalError):
            encode_integer("-0.001", 2)

    def test_overflow_de_64_bits_falha(self):
        with pytest.raises(PersistenceDecimalError):
            encode_integer(str(INT64_MAX + 1), 0)
        with pytest.raises(PersistenceDecimalError):
            encode_integer(str(INT64_MIN - 1), 0)

    def test_float_e_booleano_rejeitados(self):
        with pytest.raises(PersistenceDecimalError):
            encode_integer(1.5, 2)
        with pytest.raises(PersistenceDecimalError):
            encode_integer(True, 2)

    def test_escala_invalida_rejeitada(self):
        with pytest.raises(PersistenceDecimalError):
            encode_integer("1", -1)
        with pytest.raises(PersistenceDecimalError):
            decode_integer(1, -1)
        with pytest.raises(PersistenceDecimalError):
            encode_integer("1", True)

    def test_decode_inteiro_invalido(self):
        with pytest.raises(PersistenceDecimalError):
            decode_integer("1", 2)
        with pytest.raises(PersistenceDecimalError):
            decode_integer(True, 2)

    def test_ordenacao_numerica_em_sql_corresponde(self, runtime):
        with runtime.manager.write_transaction() as conn:
            conn.execute("CREATE TABLE precos (id INTEGER PRIMARY KEY, valor INTEGER)")
            for valor in ("10.09", "2.50", "-1.00", "10.10"):
                conn.execute(
                    "INSERT INTO precos (valor) VALUES (?)",
                    (encode_integer(valor, 2),),
                )
        with runtime.manager.connection() as conn:
            ordenados = [
                linha[0]
                for linha in conn.execute("SELECT valor FROM precos ORDER BY valor")
            ]
        assert [decode_integer(v, 2) for v in ordenados] == sorted(
            [Decimal("10.09"), Decimal("2.50"), Decimal("-1.00"), Decimal("10.10")]
        )


class TestTextCanonico:
    @pytest.mark.parametrize(
        ("entrada", "esperado"),
        [
            ("1.2300", "1.23"),
            ("1E+3", "1000"),
            ("-0.00", "0"),
            ("0.0010", "0.001"),
            ("-1.50", "-1.5"),
            ("100", "100"),
            ("0", "0"),
            (".5", "0.5"),
        ],
    )
    def test_forma_canonica(self, entrada, esperado):
        assert canonical_text(entrada) == esperado

    def test_ida_e_volta_texto(self):
        original = Decimal("-12345.678900")
        texto = canonical_text(original)
        assert parse_text(texto) == original

    @pytest.mark.parametrize(
        "invalido",
        ["", "abc", "NaN", "Infinity", "-inf", "1_000", " 1", "1,5"],
    )
    def test_texto_invalido_rejeitado(self, invalido):
        with pytest.raises(PersistenceDecimalError):
            parse_text(invalido)

    def test_nan_e_infinito_rejeitados(self):
        for valor in (Decimal("NaN"), Decimal("Infinity"), Decimal("-Infinity")):
            with pytest.raises(PersistenceDecimalError):
                canonical_text(valor)

    def test_literal_original_preservada(self):
        assert literal_text("1.2300") == "1.2300"
        assert literal_text(Decimal("1.2300")) == "1.2300"


class TestHibrido:
    def test_consistencia_do_valor_hibrido(self):
        hibrido = encode_hybrid("1.2300", 2)
        assert hibrido == HybridDecimal(
            integer=123,
            canonical_text="1.23",
            literal_text="1.2300",
        )
        assert decode_hybrid(hibrido, 2) == Decimal("1.23")
        assert hybrid_is_consistent(123, 2, "1.23", "1.2300") is True
        assert hybrid_is_consistent(123, 2, "1.24", "1.2300") is False

    def test_literal_divergente_rejeitada(self):
        with pytest.raises(PersistenceDecimalError):
            encode_hybrid("1.24", 2, literal="1.23")
        with pytest.raises(PersistenceDecimalError):
            decode_hybrid(
                HybridDecimal(124, "1.24", "1.2300"), 2
            )

    def test_representacao_invalida_rejeitada(self):
        with pytest.raises(PersistenceDecimalError):
            decode_hybrid(123, 2)

    def test_hibrido_inconsistente_detectado(self):
        with pytest.raises(PersistenceDecimalError):
            decode_hybrid(HybridDecimal(123, "9.99", "1.23"), 2)


class TestInventario:
    def _spec(self, **kwargs):
        base = dict(
            table="mercado",
            field="preco",
            source="b3",
            unit="BRL",
            strategy=DecimalStrategy.INTEGER_SCALED,
            scale=2,
            precision="2",
            min_magnitude="0",
            max_magnitude="1000000",
            operations=("filtro", "ordenacao"),
        )
        base.update(kwargs)
        return DecimalFieldSpec(**base)

    def test_campo_sem_unidade_escala_ou_estrategia_reprova(self):
        with pytest.raises(PersistenceDecimalError):
            self._spec(unit="").validate()
        with pytest.raises(PersistenceDecimalError):
            self._spec(scale=None).validate()
        with pytest.raises(PersistenceDecimalError):
            self._spec(strategy=None).validate()
        with pytest.raises(PersistenceDecimalError):
            self._spec(strategy="invalida").validate()
        with pytest.raises(PersistenceDecimalError):
            self._spec(source="").validate()

    def test_hibrido_exige_preservacao_da_literal(self):
        spec = self._spec(
            strategy=DecimalStrategy.HYBRID,
            preserve_literal=False,
        )
        with pytest.raises(PersistenceDecimalError):
            spec.validate()

    def test_registro_e_matriz(self):
        inventario = DecimalInventory()
        spec = self._spec()
        inventario.register(spec)
        assert inventario.get("mercado", "preco") is spec
        matriz = inventario.matrix()
        assert matriz[0]["table"] == "mercado"
        assert matriz[0]["strategy"] == "integer_scaled"
        assert matriz[0]["unit"] == "BRL"
        with pytest.raises(PersistenceDecimalError):
            inventario.register(self._spec())
        with pytest.raises(PersistenceDecimalError):
            inventario.verify([("mercado", "outro")])

    def test_codec_usa_inventario_e_conversor_central(self):
        inventario = DecimalInventory()
        inventario.register(self._spec())
        inventario.register(
            self._spec(
                field="variacao",
                strategy=DecimalStrategy.TEXT_CANONICAL,
                scale=None,
            )
        )
        inventario.register(
            self._spec(
                field="hibrido",
                strategy=DecimalStrategy.HYBRID,
                preserve_literal=True,
            )
        )
        codec = DecimalCodec(inventario)
        codificado = codec.encode("mercado", "preco", "12.50")
        assert codificado == 1250
        assert codec.decode("mercado", "preco", codificado) == Decimal("12.50")
        texto = codec.encode("mercado", "variacao", Decimal("1.2300"))
        assert texto == "1.23"
        assert codec.decode("mercado", "variacao", texto) == Decimal("1.23")
        hibrido = codec.encode("mercado", "hibrido", "1.2300")
        assert isinstance(hibrido, HybridDecimal)
        assert codec.decode("mercado", "hibrido", hibrido) == Decimal("1.23")
        with pytest.raises(PersistenceDecimalError):
            codec.encode("mercado", "ausente", "1")
        with pytest.raises(PersistenceDecimalError):
            DecimalCodec().encode("mercado", "preco", "1")

    def test_inventario_novo_nao_escolhe_escalas_de_dominio(self):
        assert DecimalInventory().matrix() == []


class TestArredondamentoExplicito:
    def test_arredondamento_sem_politica_rejeitado(self):
        with pytest.raises(PersistenceDecimalError):
            round_decimal("1.235", 2, "ROUND_HALF_UP", policy="")

    def test_arredondamento_com_politica_explicita(self):
        valor = round_decimal(
            "1.235", 2, "ROUND_HALF_UP", policy="financeiro: duas casas"
        )
        assert valor == Decimal("1.24")
