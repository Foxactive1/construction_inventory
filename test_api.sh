#!/bin/bash
TOKEN="eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJzdWIiOiJhZG1pbkB0ZXN0ZS5jb20iLCJleHAiOjE4MjAxNDMwMjZ9.qdcT9061OBWRx7tKzvN3kLd5aNPG8XT3cZIRLkhe--s"
BASE_URL="http://localhost:8000/api/v1"

echo "=== Criando Categoria ==="
curl -X POST $BASE_URL/materiais/categorias/ -H "Authorization: Bearer $TOKEN" -H "Content-Type: application/json" -d '{"nome":"Teste","descricao":"Teste"}'
echo

echo "=== Listando Categorias ==="
curl $BASE_URL/materiais/categorias/ -H "Authorization: Bearer $TOKEN"
echo