import { AlertTriangle, X } from "lucide-react";
import { Field, Modal } from "./ui.jsx";

export function OperationModals({
  modal,
  closeModal,
  form,
  setForm,
  data,
  error,
  saving,
  submit,
  team,
  teamWork,
  teamLoading,
  addTeamMember,
  removeTeamMember,
}) {
  return (
    <>
      {modal === "supplier" && (
        <Modal title="Cadastrar fornecedor" onClose={closeModal}>
          <form
            className="operation-form"
            onSubmit={(e) => {
              e.preventDefault();
              submit(
                "/fornecedores/",
                {
                  razao_social: form.razao_social,
                  cnpj: form.cnpj,
                  contato: form.contato || null,
                  telefone: form.telefone || null,
                  email: form.email || null,
                  endereco: form.endereco || null,
                  ativo: true,
                },
                "Fornecedor cadastrado com sucesso.",
              );
            }}
          >
            <Field label="Razão social">
              <input
                required
                maxLength="150"
                value={form.razao_social || ""}
                onChange={(e) =>
                  setForm({ ...form, razao_social: e.target.value })
                }
              />
            </Field>
            <div className="form-grid">
              <Field label="CNPJ">
                <input
                  required
                  maxLength="18"
                  placeholder="00.000.000/0000-00"
                  value={form.cnpj || ""}
                  onChange={(e) => setForm({ ...form, cnpj: e.target.value })}
                />
              </Field>
              <Field label="Contato">
                <input
                  maxLength="100"
                  value={form.contato || ""}
                  onChange={(e) =>
                    setForm({ ...form, contato: e.target.value })
                  }
                />
              </Field>
              <Field label="Telefone">
                <input
                  maxLength="20"
                  value={form.telefone || ""}
                  onChange={(e) =>
                    setForm({ ...form, telefone: e.target.value })
                  }
                />
              </Field>
              <Field label="E-mail">
                <input
                  type="email"
                  maxLength="150"
                  value={form.email || ""}
                  onChange={(e) => setForm({ ...form, email: e.target.value })}
                />
              </Field>
            </div>
            <Field label="Endereço">
              <input
                maxLength="200"
                value={form.endereco || ""}
                onChange={(e) => setForm({ ...form, endereco: e.target.value })}
              />
            </Field>
            {error && (
              <div className="alert">
                <AlertTriangle size={15} />
                {error}
              </div>
            )}
            <div className="modal-actions">
              <button type="button" className="secondary" onClick={closeModal}>
                Cancelar
              </button>
              <button className="primary" disabled={saving}>
                {saving ? "Salvando..." : "Salvar fornecedor"}
              </button>
            </div>
          </form>
        </Modal>
      )}
      {modal === "purchase" && (
        <Modal title="Criar pedido de compra" onClose={closeModal}>
          <form
            className="operation-form"
            onSubmit={(e) => {
              e.preventDefault();
              submit(
                "/pedidos/",
                {
                  fornecedor_id: Number(form.fornecedor_id),
                  obra_id: Number(form.obra_id),
                  observacao: form.observacao || null,
                  itens: [
                    {
                      material_id: Number(form.material_id),
                      quantidade: Number(form.quantidade),
                      valor_unitario: Number(form.valor_unitario),
                    },
                  ],
                },
                "Pedido criado como rascunho.",
              );
            }}
          >
            <div className="form-grid">
              <Field label="Fornecedor">
                <select
                  required
                  value={form.fornecedor_id || ""}
                  onChange={(e) =>
                    setForm({ ...form, fornecedor_id: e.target.value })
                  }
                >
                  <option value="">Selecione</option>
                  {data.fornecedores
                    .filter((f) => f.ativo)
                    .map((f) => (
                      <option key={f.id} value={f.id}>
                        {f.razao_social}
                      </option>
                    ))}
                </select>
              </Field>
              <Field label="Obra de destino">
                <select
                  required
                  value={form.obra_id || ""}
                  onChange={(e) =>
                    setForm({ ...form, obra_id: e.target.value })
                  }
                >
                  <option value="">Selecione</option>
                  {data.obras.map((o) => (
                    <option key={o.id} value={o.id}>
                      {o.codigo} · {o.nome}
                    </option>
                  ))}
                </select>
              </Field>
              <Field label="Material">
                <select
                  required
                  value={form.material_id || ""}
                  onChange={(e) =>
                    setForm({ ...form, material_id: e.target.value })
                  }
                >
                  <option value="">Selecione</option>
                  {data.materiais
                    .filter((m) => m.ativo)
                    .map((m) => (
                      <option key={m.id} value={m.id}>
                        {m.codigo} · {m.nome}
                      </option>
                    ))}
                </select>
              </Field>
              <Field label="Quantidade">
                <input
                  required
                  type="number"
                  min="0.01"
                  step="0.01"
                  value={form.quantidade || ""}
                  onChange={(e) =>
                    setForm({ ...form, quantidade: e.target.value })
                  }
                />
              </Field>
              <Field label="Valor unitário (R$)">
                <input
                  required
                  type="number"
                  min="0"
                  step="0.01"
                  value={form.valor_unitario || ""}
                  onChange={(e) =>
                    setForm({ ...form, valor_unitario: e.target.value })
                  }
                />
              </Field>
            </div>
            <Field label="Observação">
              <textarea
                rows="3"
                value={form.observacao || ""}
                onChange={(e) =>
                  setForm({ ...form, observacao: e.target.value })
                }
              />
            </Field>
            <p className="form-hint">
              O pedido é criado em rascunho. Após conferência, marque-o como
              enviado. O recebimento gera a movimentação de entrada e atualiza o
              saldo na mesma transação.
            </p>
            {error && (
              <div className="alert">
                <AlertTriangle size={15} />
                {error}
              </div>
            )}
            <div className="modal-actions">
              <button type="button" className="secondary" onClick={closeModal}>
                Cancelar
              </button>
              <button
                className="primary"
                disabled={
                  saving ||
                  !data.fornecedores.some((f) => f.ativo) ||
                  !data.materiais.length ||
                  !data.obras.length
                }
              >
                {saving ? "Criando..." : "Criar pedido"}
              </button>
            </div>
          </form>
        </Modal>
      )}
      {modal === "receive" && (
        <Modal title="Registrar recebimento" onClose={closeModal}>
          <form
            className="operation-form"
            onSubmit={(e) => {
              e.preventDefault();
              submit(
                `/pedidos/itens/${form.item_id}/receber`,
                { quantidade: Number(form.quantidade) },
                "Recebimento registrado e estoque atualizado.",
              );
            }}
          >
            <p className="form-hint">
              Pedido PC-{form.pedido_id} ·{" "}
              {data.materiais.find((m) => m.id === form.material_id)?.nome ||
                "Material"}{" "}
              · Quantidade pendente: {form.pendente}
            </p>
            <Field label="Quantidade recebida nesta entrega">
              <input
                required
                type="number"
                min="0.01"
                max={form.pendente}
                step="0.01"
                value={form.quantidade || ""}
                onChange={(e) =>
                  setForm({ ...form, quantidade: e.target.value })
                }
              />
            </Field>
            {error && (
              <div className="alert">
                <AlertTriangle size={15} />
                {error}
              </div>
            )}
            <div className="modal-actions">
              <button type="button" className="secondary" onClick={closeModal}>
                Cancelar
              </button>
              <button
                className="primary"
                disabled={
                  saving ||
                  !form.quantidade ||
                  Number(form.quantidade) > form.pendente
                }
              >
                {saving ? "Registrando..." : "Confirmar recebimento"}
              </button>
            </div>
          </form>
        </Modal>
      )}
      {modal === "team" && (
        <Modal
          title={"Equipe · " + (teamWork?.nome || "Obra")}
          onClose={closeModal}
        >
          <div className="team-list">
            {teamLoading ? (
              <div className="empty">Carregando equipe...</div>
            ) : team.length ? (
              team.map((member) => (
                <div className="team-member" key={member.id}>
                  <div>
                    <b>{member.usuario_nome}</b>
                    <small>
                      {member.usuario_email} · {member.papel || "Colaborador"}
                    </small>
                  </div>
                  <button
                    type="button"
                    className="action-button reject"
                    title="Remover vínculo"
                    onClick={() => removeTeamMember(member.usuario_id)}
                  >
                    <X size={14} />
                  </button>
                </div>
              ))
            ) : (
              <div className="empty">
                Nenhum colaborador vinculado a esta obra.
              </div>
            )}
          </div>
          <form className="operation-form team-form" onSubmit={addTeamMember}>
            <div className="form-grid">
              <Field label="ID do usuário">
                <input
                  required
                  type="number"
                  min="1"
                  value={form.usuario_id || ""}
                  onChange={(e) =>
                    setForm({ ...form, usuario_id: e.target.value })
                  }
                  placeholder="ID cadastrado"
                />
              </Field>
              <Field label="Papel na obra">
                <input
                  maxLength="50"
                  value={form.papel || ""}
                  onChange={(e) => setForm({ ...form, papel: e.target.value })}
                  placeholder="Ex.: Engenheiro, almoxarife"
                />
              </Field>
            </div>
            {error && (
              <div className="alert">
                <AlertTriangle size={15} />
                {error}
              </div>
            )}
            <div className="modal-actions">
              <button type="button" className="secondary" onClick={closeModal}>
                Fechar
              </button>
              <button className="primary" disabled={saving || teamLoading}>
                {saving ? "Vinculando..." : "Adicionar colaborador"}
              </button>
            </div>
          </form>
        </Modal>
      )}
      {modal === "work" && (
        <Modal
          title={form.id ? "Editar obra" : "Cadastrar obra"}
          onClose={closeModal}
        >
          <form
            className="operation-form"
            onSubmit={(e) => {
              e.preventDefault();
              const payload = {
                codigo: form.codigo.trim(),
                nome: form.nome.trim(),
                descricao: form.descricao || null,
                endereco: form.endereco || null,
                responsavel_id: form.responsavel_id
                  ? Number(form.responsavel_id)
                  : null,
                status: form.status || "ativa",
              };
              submit(
                form.id ? "/obras/" + form.id : "/obras/",
                payload,
                form.id
                  ? "Obra atualizada com sucesso."
                  : "Obra cadastrada com sucesso.",
                form.id ? "PUT" : "POST",
              );
            }}
          >
            <div className="form-grid">
              <Field label="Código">
                <input
                  required
                  maxLength="30"
                  value={form.codigo || ""}
                  onChange={(e) => setForm({ ...form, codigo: e.target.value })}
                  placeholder="OBR-001"
                />
              </Field>
              <Field label="Nome da obra">
                <input
                  required
                  maxLength="100"
                  value={form.nome || ""}
                  onChange={(e) => setForm({ ...form, nome: e.target.value })}
                  placeholder="Ex.: Residencial Horizonte"
                />
              </Field>
              {data.usuarios.length ? (
                <Field label="Responsável">
                  <select
                    value={form.responsavel_id || ""}
                    onChange={(e) =>
                      setForm({ ...form, responsavel_id: e.target.value })
                    }
                  >
                    <option value="">Não definido</option>
                    {data.usuarios
                      .filter((u) => u.ativo !== false)
                      .map((u) => (
                        <option key={u.id} value={u.id}>
                          {u.nome || u.email || "Usuário #" + u.id}
                        </option>
                      ))}
                  </select>
                </Field>
              ) : (
                <Field label="ID do responsável (opcional)">
                  <input
                    type="number"
                    min="1"
                    value={form.responsavel_id || ""}
                    onChange={(e) =>
                      setForm({ ...form, responsavel_id: e.target.value })
                    }
                    placeholder="Informe o ID cadastrado"
                  />
                </Field>
              )}
              <Field label="Status">
                <select
                  value={form.status || "ativa"}
                  onChange={(e) => setForm({ ...form, status: e.target.value })}
                >
                  <option value="ativa">Ativa</option>
                  <option value="paralisada">Paralisada</option>
                  <option value="concluida">Concluída</option>
                </select>
              </Field>
            </div>
            <Field label="Endereço">
              <input
                maxLength="200"
                value={form.endereco || ""}
                onChange={(e) => setForm({ ...form, endereco: e.target.value })}
                placeholder="Endereço da obra"
              />
            </Field>
            <Field label="Descrição">
              <textarea
                rows="3"
                value={form.descricao || ""}
                onChange={(e) =>
                  setForm({ ...form, descricao: e.target.value })
                }
                placeholder="Escopo ou observações da obra"
              />
            </Field>
            {!data.usuarios.length && (
              <p className="form-hint">
                A API valida se o responsável informado existe. O vínculo é
                opcional e pode ser definido posteriormente.
              </p>
            )}
            {error && (
              <div className="alert">
                <AlertTriangle size={15} />
                {error}
              </div>
            )}
            <div className="modal-actions">
              <button type="button" className="secondary" onClick={closeModal}>
                Cancelar
              </button>
              <button className="primary" disabled={saving}>
                {saving
                  ? "Salvando..."
                  : form.id
                    ? "Salvar alterações"
                    : "Cadastrar obra"}
              </button>
            </div>
          </form>
        </Modal>
      )}
      {modal === "material" && (
        <Modal title="Cadastrar material" onClose={closeModal}>
          <form
            className="operation-form"
            onSubmit={(e) => {
              e.preventDefault();
              submit(
                "/materiais/",
                {
                  codigo: form.codigo,
                  nome: form.nome,
                  descricao: form.descricao || null,
                  categoria_id: Number(form.categoria_id),
                  unidade_id: Number(form.unidade_id),
                  estoque_minimo: Number(form.estoque_minimo || 0),
                  estoque_maximo: Number(form.estoque_maximo || 0),
                  custo_medio: 0,
                  ativo: true,
                },
                "Material cadastrado com sucesso.",
              );
            }}
          >
            <div className="form-grid">
              <Field label="Código">
                <input
                  required
                  maxLength="30"
                  value={form.codigo || ""}
                  onChange={(e) => setForm({ ...form, codigo: e.target.value })}
                />
              </Field>
              <Field label="Nome do material">
                <input
                  required
                  maxLength="100"
                  value={form.nome || ""}
                  onChange={(e) => setForm({ ...form, nome: e.target.value })}
                />
              </Field>
              <Field label="Categoria">
                <select
                  required
                  value={form.categoria_id || ""}
                  onChange={(e) =>
                    setForm({ ...form, categoria_id: e.target.value })
                  }
                >
                  <option value="">Selecione</option>
                  {data.categorias.map((c) => (
                    <option key={c.id} value={c.id}>
                      {c.nome}
                    </option>
                  ))}
                </select>
              </Field>
              <Field label="Unidade de medida">
                <select
                  required
                  value={form.unidade_id || ""}
                  onChange={(e) =>
                    setForm({ ...form, unidade_id: e.target.value })
                  }
                >
                  <option value="">Selecione</option>
                  {data.unidades.map((u) => (
                    <option key={u.id} value={u.id}>
                      {u.sigla} · {u.descricao}
                    </option>
                  ))}
                </select>
              </Field>
              <Field label="Estoque mínimo">
                <input
                  type="number"
                  min="0"
                  step="0.01"
                  value={form.estoque_minimo || "0"}
                  onChange={(e) =>
                    setForm({ ...form, estoque_minimo: e.target.value })
                  }
                />
              </Field>
              <Field label="Estoque máximo">
                <input
                  type="number"
                  min="0"
                  step="0.01"
                  value={form.estoque_maximo || "0"}
                  onChange={(e) =>
                    setForm({ ...form, estoque_maximo: e.target.value })
                  }
                />
              </Field>
            </div>
            <Field label="Descrição">
              <textarea
                rows="3"
                value={form.descricao || ""}
                onChange={(e) =>
                  setForm({ ...form, descricao: e.target.value })
                }
              />
            </Field>
            {!data.categorias.length || !data.unidades.length ? (
              <p className="form-hint">
                Cadastre categorias e unidades de medida pela API antes de criar
                materiais.
              </p>
            ) : null}
            {error && (
              <div className="alert">
                <AlertTriangle size={15} />
                {error}
              </div>
            )}
            <div className="modal-actions">
              <button type="button" className="secondary" onClick={closeModal}>
                Cancelar
              </button>
              <button
                className="primary"
                disabled={
                  saving || !data.categorias.length || !data.unidades.length
                }
              >
                {saving ? "Salvando..." : "Salvar material"}
              </button>
            </div>
          </form>
        </Modal>
      )}

      {modal === "movement" && (
        <Modal title="Registrar movimentação" onClose={closeModal}>
          <form
            className="operation-form"
            onSubmit={(e) => {
              e.preventDefault();
              submit(
                "/movimentacoes/",
                {
                  obra_id: Number(form.obra_id),
                  material_id: Number(form.material_id),
                  tipo: form.tipo || "entrada",
                  quantidade: Number(form.quantidade),
                  valor_unitario:
                    form.valor_unitario === ""
                      ? null
                      : Number(form.valor_unitario),
                  documento: form.documento || null,
                  observacao: form.observacao || null,
                },
                "Movimentação registrada; saldo atualizado pelo razão de estoque.",
              );
            }}
          >
            <div className="form-grid">
              <Field label="Obra">
                <select
                  required
                  value={form.obra_id || ""}
                  onChange={(e) =>
                    setForm({ ...form, obra_id: e.target.value })
                  }
                >
                  <option value="">Selecione</option>
                  {data.obras.map((o) => (
                    <option key={o.id} value={o.id}>
                      {o.codigo} · {o.nome}
                    </option>
                  ))}
                </select>
              </Field>
              <Field label="Material">
                <select
                  required
                  value={form.material_id || ""}
                  onChange={(e) =>
                    setForm({ ...form, material_id: e.target.value })
                  }
                >
                  <option value="">Selecione</option>
                  {data.materiais
                    .filter((m) => m.ativo !== false)
                    .map((m) => (
                      <option key={m.id} value={m.id}>
                        {m.codigo} · {m.nome}
                      </option>
                    ))}
                </select>
              </Field>
              <Field label="Tipo de movimentação">
                <select
                  required
                  value={form.tipo || "entrada"}
                  onChange={(e) => setForm({ ...form, tipo: e.target.value })}
                >
                  <option value="entrada">Entrada</option>
                  <option value="saida">Saída</option>
                </select>
              </Field>
              <Field label="Quantidade">
                <input
                  required
                  type="number"
                  min="0.01"
                  step="0.01"
                  value={form.quantidade || ""}
                  onChange={(e) =>
                    setForm({ ...form, quantidade: e.target.value })
                  }
                />
              </Field>
              <Field label="Valor unitário (R$)">
                <input
                  type="number"
                  min="0"
                  step="0.01"
                  value={form.valor_unitario ?? ""}
                  onChange={(e) =>
                    setForm({ ...form, valor_unitario: e.target.value })
                  }
                />
              </Field>
              <Field label="Documento / NF">
                <input
                  maxLength="100"
                  value={form.documento || ""}
                  onChange={(e) =>
                    setForm({ ...form, documento: e.target.value })
                  }
                />
              </Field>
            </div>
            <Field label="Observação">
              <textarea
                rows="3"
                value={form.observacao || ""}
                onChange={(e) =>
                  setForm({ ...form, observacao: e.target.value })
                }
              />
            </Field>
            <p className="form-hint">
              O saldo não é editado diretamente. A API valida disponibilidade e
              registra a movimentação para manter a trilha de auditoria.
            </p>
            {error && (
              <div className="alert">
                <AlertTriangle size={15} />
                {error}
              </div>
            )}
            <div className="modal-actions">
              <button type="button" className="secondary" onClick={closeModal}>
                Cancelar
              </button>
              <button className="primary" disabled={saving}>
                {saving ? "Registrando..." : "Registrar movimentação"}
              </button>
            </div>
          </form>
        </Modal>
      )}

      {modal === "request" && (
        <Modal title="Nova solicitação de material" onClose={closeModal}>
          <form
            className="operation-form"
            onSubmit={(e) => {
              e.preventDefault();
              submit(
                "/solicitacoes/",
                {
                  obra_id: Number(form.obra_id),
                  material_id: Number(form.material_id),
                  quantidade: Number(form.quantidade),
                  justificativa: form.justificativa || null,
                },
                "Solicitação enviada para análise.",
              );
            }}
          >
            <div className="form-grid">
              <Field label="Obra">
                <select
                  required
                  value={form.obra_id || ""}
                  onChange={(e) =>
                    setForm({ ...form, obra_id: e.target.value })
                  }
                >
                  <option value="">Selecione</option>
                  {data.obras.map((o) => (
                    <option key={o.id} value={o.id}>
                      {o.codigo} · {o.nome}
                    </option>
                  ))}
                </select>
              </Field>
              <Field label="Material">
                <select
                  required
                  value={form.material_id || ""}
                  onChange={(e) =>
                    setForm({ ...form, material_id: e.target.value })
                  }
                >
                  <option value="">Selecione</option>
                  {data.materiais
                    .filter((m) => m.ativo !== false)
                    .map((m) => (
                      <option key={m.id} value={m.id}>
                        {m.codigo} · {m.nome}
                      </option>
                    ))}
                </select>
              </Field>
            </div>
            <Field label="Quantidade solicitada">
              <input
                required
                type="number"
                min="0.01"
                step="0.01"
                value={form.quantidade || ""}
                onChange={(e) =>
                  setForm({ ...form, quantidade: e.target.value })
                }
              />
            </Field>
            <Field label="Justificativa">
              <textarea
                rows="3"
                value={form.justificativa || ""}
                onChange={(e) =>
                  setForm({ ...form, justificativa: e.target.value })
                }
              />
            </Field>
            {error && (
              <div className="alert">
                <AlertTriangle size={15} />
                {error}
              </div>
            )}
            <div className="modal-actions">
              <button type="button" className="secondary" onClick={closeModal}>
                Cancelar
              </button>
              <button className="primary" disabled={saving}>
                {saving ? "Enviando..." : "Enviar solicitação"}
              </button>
            </div>
          </form>
        </Modal>
      )}
    </>
  );
}
