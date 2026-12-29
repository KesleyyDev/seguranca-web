# IDOR em uma clínica: ataque e correção

Um paciente entra na própria conta, troca um número e vê ou cancela a consulta de outro. Este projeto mostra essa falha funcionando, a correção e os testes.

> Projeto de estudo, com dados inventados. Rode só na sua máquina.

## A falha

Imagine um hotel em que a chave do quarto 1042 também abre o 1043. O hóspede entrou certo e tem reserva, mas a fechadura só confere se a chave é do hotel, e não de quem é o quarto.

No site é igual: o servidor confere se a pessoa fez login, mas não confere se a consulta é dela. O nome dessa falha é **IDOR** (Insecure Direct Object Reference), um tipo de quebra de controle de acesso.

**O estrago:** qualquer paciente lê o motivo da consulta de outro e pode cancelá-la. Para a clínica, parece que foi o próprio paciente que cancelou.

## Como rodar

Precisa só do Python 3, sem instalar mais nada.

```bash
python3 vulneravel.py
```

Abra `http://localhost:8000` e entre com `ana` / `ana123` ou `bruno` / `bruno123`. Para parar, use `Ctrl+C`.

## O ataque

**Ver a consulta de outro paciente**

1. Entre como Ana e abra a consulta 1042, que é dela.
2. Troque `id=1042` por `id=1043` no endereço.
3. Aparece a consulta do Bruno.

**Cancelar a consulta de outro paciente**

1. Ainda como Ana, volte para a consulta 1042 e inspecione o botão "Cancelar consulta".
2. Nos campos escondidos, troque `id` para `1043` e `paciente_id` para `2`.
3. Clique no botão. A consulta do Bruno é cancelada.

Esconder o campo não protege nada: tudo que está na página pode ser alterado por quem está usando.

## A correção

**Ao ver:** a busca passou a exigir que a consulta seja do paciente logado.

```sql
-- antes
SELECT ... FROM consultas WHERE id = ?

-- depois
SELECT ... FROM consultas WHERE id = ? AND paciente_id = ?
```

**Ao cancelar:** a busca já conferia o dono, mas acreditava no número enviado pela página. Agora ele vem do login, guardado no servidor.

```python
# antes: o que a pessoa mandou
paciente_id = form.get("paciente_id", [""])[0]

# depois: quem está logado
paciente_id = self.paciente_logado()
```

O campo escondido saiu do formulário, porque não serve para mais nada.

Trocar o `id` por um código aleatório não resolveria: o código pode vazar em um link ou no histórico, e o servidor continuaria sem conferir o dono.

## Os testes

```bash
python3 testes.py
```

| Teste | Vulnerável | Corrigido |
|---|---|---|
| Ana vê a consulta do Bruno | consegue | não encontrada |
| Ana cancela a consulta do Bruno | consegue | não encontrada, e continua marcada |
| Cancelar sem login | não testado | vai para o login |
| Cada um vê e cancela a própria | não testado | funciona |

## O que aprendi

- **Testar os dois lados.** Em uma das minhas tentativas o ataque falhava, mas o botão tinha parado de funcionar para todo mundo. Só o teste do uso normal mostra isso.
- **Conferir em cada ação.** Proteger a tela de ver não protege o botão de cancelar, porque são pedidos diferentes.
- **Não confiar no navegador** para dizer quem a pessoa é.

## Limites

É um laboratório, não um sistema pronto. As senhas, por exemplo, ficam em texto puro, o que não pode acontecer em um sistema real.

## Como foi feito

O laboratório, os testes e a primeira versão deste texto foram feitos com ajuda de IA (Claude). Eu explorei as falhas e escrevi as correções na versão de treino, com dicas.
