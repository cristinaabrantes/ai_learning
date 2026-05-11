# ai_learning
Used to save progress on quick courses

# Current flow: 
```
Utilizador (linguagem natural)
    ↓
OpenAI gpt-4o-mini (interpreta & roteia)
    ↓
Define qual SKILL usar (list_users, grant, revoke)
    ↓
Skill executa a Fabric REST API
    ↓
Resposta formatada ao utilizador
```


# O que OpenAI faz:

1 - Interpreta linguagem natural > entende o que quer dizer
2 - Detecta a intenção > list_users? grant_access? revoke_access?
3 - Extrai parâmetros > workspace_id, email, role
4 - Roteia para skill correto > chama o tool certo
5 - Formata resposta > transforma JSON em texto amigável