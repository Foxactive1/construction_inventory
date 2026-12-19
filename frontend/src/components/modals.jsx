import { Loader2, Plus, Trash2, X } from "lucide-react";
import {
  isPositive2Decimals,
  isValidCnpj,
  isValidStockRange,
  maskCnpj,
  maskPhone,
  normalizeEmail,
  passwordProblem,
} from "../utils/validation.js";
import { PROFILE_LEVELS, profileLevel } from "../utils/roles.js";
import { Field, FormError, Modal } from "./ui.jsx";

const DECIMAL_MSG = "Use no máximo 2 casas decimais nas quantidades e valores.";

export function OperationModals({
  modal,
  closeModal,
  form,
  setForm,
  data,
  error,
  setError,
  saving,
  submit,
  team,
  teamWork,
  teamLoading,
  addTeamMember,
  removeTeamMember,
  pendingActions = {},
}) {
  const activeMaterials = data.materiais.filter((m) => m.ativo !== false);
  const activeSuppliers = data.fornecedores.filter((f) => f.ativo);
  const activeCategories = data.categorias.filter((c) => c.ativo !== false);
  const activeUnits = data.unidades.filter((u) => u.ativo !== false);

  function fail(message) {
    setError(message);
  }

  // ---- purchase items (API accepts N itens; modal grows rows) ----
  const purchaseItems =
    Array.isArray(form.itens) && form.itens.length ? form.itens : [{}];
  function setPurchaseItem(index, patch) {
    const itens = purchaseItems.map((item, i) =>
      i === index ? { ...item, ...patch } : item,
    );
    setForm({ ...form, itens });
  }
  function addPurchaseItem() {
    setForm({ ...form, itens: [...purchaseItems, {}] });
  }
  function removePurchaseItem(index) {
    if (purchaseItems.length <= 1) return;
    setForm({
      ...form,
      itens: purchaseItems.filter((_, i) => i !== index),
    });
  }

  const movementType = form.tipo || "entrada";
  const isTransfer = movementType === "transferencia_saida";

  return (
    <>
      {modal === "supplier" && (
        <Modal title="Cadastrar fornecedor" onClose={closeModal}>
          <form
            className="operation-form"
            onSubmit={(e) => {
              e.preventDefault();
              if (!isValidCnpj(form.cnpj)) {
                fail("CNPJ inválido: confira os números e os dígitos verificadores.");
                return;
              }
              submit(
                "/fornecedores/",
                {
                  razao_social: (form.razao_social || "").trim(),
                  cnpj: form.cnpj,
                  contato: form.contato || null,
                  telefone: form.telefone || null,
                  email: form.email ? normalizeEmail(form.email) : null,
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
                  inputMode="numeric"
                  maxLength="18"
                  placeholder="00.000.000/0000-00"
                  value={form.cnpj || ""}
                  onChange={(e) =>
                    setForm({ ...form, cnpj: maskCnpj(e.target.value) })
                  }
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
                  type="tel"
                  inputMode="tel"
                  maxLength="15"
                  placeholder="(00) 00000-0000"
                  value={form.telefone || ""}
                  onChange={(e) =>
                    setForm({ ...form, telefone: maskPhone(e.target.value) })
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
            <FormError message={error} />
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
              const materialIds = purchaseItems.map((i) =>
                Number(i.material_id),
              );
              if (new Set(materialIds).size !== materialIds.length) {
                fail("Cada material pode aparecer uma única vez no pedido; ajuste as quantidades.");
                return;
              }
              if (
                purchaseItems.some(
                  (i) =>
                    !isPositive2Decimals(i.quantidade) ||
                    !isPositive2Decimals(i.valor_unitario),
                )
              ) {
                fail(
                  "Quantidade e valor unitário de cada item devem ser maiores que zero, com no máximo 2 casas decimais.",
                );
                return;
              }
              submit(
                "/pedidos/",
                {
                  fornecedor_id: Number(form.fornecedor_id),
                  obra_id: Number(form.obra_id),
                  observacao: form.observacao || null,
                  itens: purchaseItems.map((i) => ({
                    material_id: Number(i.material_id),
                    quantidade: Number(i.quantidade),
                    valor_unitario: Number(i.valor_unitario),
                  })),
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
                  {activeSuppliers.map((f) => (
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
            </div>
            <div className="purchase-items">
              <div className="purchase-items-head">
                <span>Itens do pedido</span>
                <button
                  type="button"
                  className="secondary compact-button"
                  onClick={addPurchaseItem}
                  disabled={saving}
                >
                  <Plus size={14} aria-hidden="true" /> Adicionar item
                </button>
              </div>
              {purchaseItems.map((item, index) => (
                <div className="purchase-item-row" key={index}>
                  <Field label={`Material ${index + 1}`}>
                    <select
                      required
                      value={item.material_id || ""}
                      onChange={(e) =>
                        setPurchaseItem(index, {
                          material_id: e.target.value,
                        })
                      }
                    >
                      <option value="">Selecione</option>
                      {activeMaterials.map((m) => (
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
                      inputMode="decimal"
                      min="0.01"
                      step="0.01"
                      value={item.quantidade || ""}
                      onChange={(e) =>
                        setPurchaseItem(index, {
                          quantidade: e.target.value,
                        })
                      }
                    />
                  </Field>
                  <Field label="Valor unitário (R$)">
                    <input
                      required
                      type="number"
                      inputMode="decimal"
                      min="0.01"
                      step="0.01"
                      value={item.valor_unitario || ""}
                      onChange={(e) =>
                        setPurchaseItem(index, {
                          valor_unitario: e.target.value,
                        })
                      }
                    />
                  </Field>
                  <button
                    type="button"
                    className="action-button reject purchase-item-remove"
                    title="Remover item"
                    aria-label={`Remover item ${index + 1} do pedido`}
                    disabled={saving || purchaseItems.length <= 1}
                    onClick={() => removePurchaseItem(index)}
                  >
                    <Trash2 size={14} aria-hidden="true" />
                  </button>
                </div>
              ))}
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
            <FormError message={error} />
            <div className="modal-actions">
              <button type="button" className="secondary" onClick={closeModal}>
                Cancelar
              </button>
              <button
                className="primary"
                disabled={
                  saving ||
                  !activeSuppliers.length ||
                  !activeMaterials.length ||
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
              if (!isPositive2Decimals(form.quantidade)) {
                fail(`Quantidade recebida deve ser maior que zero. ${DECIMAL_MSG}`);
                return;
              }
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
                inputMode="decimal"
                min="0.01"
                max={form.pendente}
                step="0.01"
                value={form.quantidade || ""}
                onChange={(e) =>
                  setForm({ ...form, quantidade: e.target.value })
                }
              />
            </Field>
            <FormError message={error} />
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
              team.map((member) => {
                const removing = Boolean(
                  pendingActions[`team-remove-${member.usuario_id}`],
                );
                return (
                  <div className="team-member" key={member.id}>
                    <div>
                      <b>{member.usuario_nome}</b>
                      <small>
                        {[member.usuario_email, member.papel || "Colaborador"]
                          .filter(Boolean)
                          .join(" · ")}
                      </small>
                    </div>
                    <button
                      type="button"
                      className="action-button reject"
                      title="Remover vínculo"
                      aria-label={`Remover ${member.usuario_nome || "colaborador"} da equipe`}
                      disabled={removing}
                      onClick={() => removeTeamMember(member.usuario_id)}
                    >
                      {removing ? (
                        <Loader2 size={14} className="spin" aria-hidden="true" />
                      ) : (
                        <X size={14} aria-hidden="true" />
                      )}
                    </button>
                  </div>
                );
              })
            ) : (
              <div className="empty">
                Nenhum colaborador vinculado a esta obra.
              </div>
            )}
          </div>
          <form className="operation-form team-form" onSubmit={addTeamMember}>
            <div className="form-grid">
              {data.usuarios.length ? (
                <Field label="Usuário">
                  <select
                    required
                    value={form.usuario_id || ""}
                    onChange={(e) =>
                      setForm({ ...form, usuario_id: e.target.value })
                    }
                  >
                    <option value="">Selecione</option>
                    {data.usuarios
                      .filter((u) => u.ativo !== false)
                      .map((u) => {
                        const alreadyMember = team.some(
                          (member) => member.usuario_id === u.id,
                        );
                        return (
                          <option
                            key={u.id}
                            value={u.id}
                            disabled={alreadyMember}
                          >
                            {u.nome || u.email || "Usuário #" + u.id}
                            {alreadyMember ? " (já na equipe)" : ""}
                          </option>
                        );
                      })}
                  </select>
                </Field>
              ) : (
                <Field
                  label="ID do usuário"
                  hint="A lista de usuários só aparece para administradores. Informe o ID cadastrado ou peça ao administrador para vincular."
                >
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
              )}
              <Field label="Papel na obra">
                <input
                  maxLength="50"
                  value={form.papel || ""}
                  onChange={(e) => setForm({ ...form, papel: e.target.value })}
                  placeholder="Ex.: Engenheiro, almoxarife"
                />
              </Field>
            </div>
            <FormError message={error} />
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
                codigo: (form.codigo || "").trim(),
                nome: (form.nome || "").trim(),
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
                <Field
                  label="ID do responsável (opcional)"
                  hint="A lista de usuários só aparece para administradores; informe o ID cadastrado se souber."
                >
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
            <FormError message={error} />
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
              if (!isValidStockRange(form.estoque_minimo, form.estoque_maximo)) {
                fail(
                  "Estoque máximo deve ser maior ou igual ao mínimo (ou 0 para sem teto), com no máximo 2 casas decimais.",
                );
                return;
              }
              submit(
                "/materiais/",
                {
                  codigo: (form.codigo || "").trim(),
                  nome: (form.nome || "").trim(),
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
                  {activeCategories.map((c) => (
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
                  {activeUnits.map((u) => (
                    <option key={u.id} value={u.id}>
                      {u.sigla} · {u.descricao}
                    </option>
                  ))}
                </select>
              </Field>
              <Field
                label="Estoque mínimo"
                hint="0 desativa o alerta de estoque crítico."
              >
                <input
                  type="number"
                  inputMode="decimal"
                  min="0"
                  step="0.01"
                  value={form.estoque_minimo ?? "0"}
                  onChange={(e) =>
                    setForm({ ...form, estoque_minimo: e.target.value })
                  }
                />
              </Field>
              <Field label="Estoque máximo" hint="0 = sem teto.">
                <input
                  type="number"
                  inputMode="decimal"
                  min="0"
                  step="0.01"
                  value={form.estoque_maximo ?? "0"}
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
            {!activeCategories.length || !activeUnits.length ? (
              <p className="form-hint">
                Cadastre categorias e unidades de medida ativas nos painéis
                abaixo do catálogo de materiais antes de criar materiais.
              </p>
            ) : null}
            <FormError message={error} />
            <div className="modal-actions">
              <button type="button" className="secondary" onClick={closeModal}>
                Cancelar
              </button>
              <button
                className="primary"
                disabled={
                  saving || !activeCategories.length || !activeUnits.length
                }
              >
                {saving ? "Salvando..." : "Salvar material"}
              </button>
            </div>
          </form>
        </Modal>
      )}

      {modal === "category" && (
        <Modal
          title={form.id ? "Editar categoria" : "Cadastrar categoria"}
          onClose={closeModal}
        >
          <form
            className="operation-form"
            onSubmit={(e) => {
              e.preventDefault();
              const payload = {
                nome: (form.nome || "").trim(),
                descricao: (form.descricao || "").trim() || null,
                ativo: form.ativo !== false,
              };
              if (form.id) {
                submit(
                  `/materiais/categorias/${form.id}`,
                  payload,
                  "Categoria atualizada com sucesso.",
                  "PUT",
                );
              } else {
                submit(
                  "/materiais/categorias",
                  payload,
                  "Categoria cadastrada com sucesso.",
                );
              }
            }}
          >
            <Field label="Nome da categoria">
              <input
                required
                maxLength="80"
                placeholder="Ex.: Estrutura, Elétrica, Hidráulica"
                value={form.nome || ""}
                onChange={(e) => setForm({ ...form, nome: e.target.value })}
              />
            </Field>
            <Field label="Descrição">
              <textarea
                rows="3"
                maxLength="200"
                value={form.descricao || ""}
                onChange={(e) =>
                  setForm({ ...form, descricao: e.target.value })
                }
              />
            </Field>
            <FormError message={error} />
            <div className="modal-actions">
              <button type="button" className="secondary" onClick={closeModal}>
                Cancelar
              </button>
              <button className="primary" disabled={saving}>
                {saving
                  ? "Salvando..."
                  : form.id
                    ? "Salvar alterações"
                    : "Cadastrar categoria"}
              </button>
            </div>
          </form>
        </Modal>
      )}
      {modal === "unit" && (
        <Modal
          title={form.id ? "Editar unidade de medida" : "Cadastrar unidade de medida"}
          onClose={closeModal}
        >
          <form
            className="operation-form"
            onSubmit={(e) => {
              e.preventDefault();
              const payload = {
                sigla: (form.sigla || "").trim(),
                descricao: (form.descricao || "").trim() || null,
                ativo: form.ativo !== false,
              };
              if (form.id) {
                submit(
                  `/materiais/unidades/${form.id}`,
                  payload,
                  "Unidade de medida atualizada com sucesso.",
                  "PUT",
                );
              } else {
                submit(
                  "/materiais/unidades",
                  payload,
                  "Unidade de medida cadastrada com sucesso.",
                );
              }
            }}
          >
            <Field label="Sigla">
              <input
                required
                maxLength="10"
                placeholder="Ex.: un, kg, m, m², sc"
                value={form.sigla || ""}
                onChange={(e) => setForm({ ...form, sigla: e.target.value })}
              />
            </Field>
            <Field label="Descrição">
              <input
                maxLength="100"
                placeholder="Ex.: Unidade, Quilograma, Metro"
                value={form.descricao || ""}
                onChange={(e) =>
                  setForm({ ...form, descricao: e.target.value })
                }
              />
            </Field>
            <FormError message={error} />
            <div className="modal-actions">
              <button type="button" className="secondary" onClick={closeModal}>
                Cancelar
              </button>
              <button className="primary" disabled={saving}>
                {saving
                  ? "Salvando..."
                  : form.id
                    ? "Salvar alterações"
                    : "Cadastrar unidade"}
              </button>
            </div>
          </form>
        </Modal>
      )}


      {modal === "user" && (
        <Modal
          title={form.id ? "Editar usuário" : "Cadastrar usuário"}
          onClose={closeModal}
        >
          <form
            className="operation-form"
            onSubmit={(e) => {
              e.preventDefault();
              const email = normalizeEmail(form.email);
              if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email)) {
                fail("E-mail inválido: confira o endereço informado.");
                return;
              }
              if (!form.perfil_id) {
                fail("Selecione o perfil de acesso do usuário.");
                return;
              }
              const senha = form.senha || "";
              if (!form.id || senha) {
                const problem = passwordProblem(senha);
                if (problem) {
                  fail(problem);
                  return;
                }
              }
              const payload = {
                nome: (form.nome || "").trim(),
                email,
                perfil_id: Number(form.perfil_id),
                ativo: form.ativo !== false,
                ...(senha ? { senha } : {}),
              };
              if (form.id) {
                submit(
                  `/usuarios/${form.id}`,
                  payload,
                  "Usuário atualizado com sucesso.",
                  "PUT",
                );
              } else {
                submit("/usuarios/", payload, "Usuário cadastrado com sucesso.");
              }
            }}
          >
            <Field label="Nome">
              <input
                required
                maxLength="100"
                placeholder="Nome completo"
                value={form.nome || ""}
                onChange={(e) => setForm({ ...form, nome: e.target.value })}
              />
            </Field>
            <Field label="E-mail">
              <input
                required
                type="email"
                maxLength="150"
                placeholder="usuario@empresa.com.br"
                value={form.email || ""}
                onChange={(e) => setForm({ ...form, email: e.target.value })}
              />
            </Field>
            <Field
              label="Perfil de acesso"
              hint="O perfil define o que o usuário pode ver e fazer no sistema."
            >
              <select
                required
                value={form.perfil_id || ""}
                onChange={(e) =>
                  setForm({ ...form, perfil_id: e.target.value })
                }
              >
                <option value="">Selecione o perfil</option>
                {(data.perfis || []).map((p) => (
                  <option key={p.id} value={p.id}>
                    {p.nome}
                    {profileLevel(p.nome) === undefined
                      ? " (sem nível conhecido)"
                      : ` (nível ${profileLevel(p.nome)})`}
                  </option>
                ))}
              </select>
            </Field>
            <Field
              label={form.id ? "Nova senha (opcional)" : "Senha"}
              hint={
                form.id
                  ? "Deixe em branco para manter a senha atual. Mínimo 12 caracteres, com maiúscula, minúscula, número e caractere especial."
                  : "Mínimo 12 caracteres, com maiúscula, minúscula, número e caractere especial."
              }
            >
              <input
                type="password"
                required={!form.id}
                maxLength="128"
                autoComplete="new-password"
                value={form.senha || ""}
                onChange={(e) => setForm({ ...form, senha: e.target.value })}
              />
            </Field>
            <FormError message={error} />
            <div className="modal-actions">
              <button type="button" className="secondary" onClick={closeModal}>
                Cancelar
              </button>
              <button className="primary" disabled={saving}>
                {saving
                  ? "Salvando..."
                  : form.id
                    ? "Salvar alterações"
                    : "Cadastrar usuário"}
              </button>
            </div>
          </form>
        </Modal>
      )}
      {modal === "profile" && (
        <Modal
          title={form.id ? "Editar perfil de acesso" : "Cadastrar perfil de acesso"}
          onClose={closeModal}
        >
          <form
            className="operation-form"
            onSubmit={(e) => {
              e.preventDefault();
              if (!form.nome) {
                fail("Selecione o nome do perfil.");
                return;
              }
              const payload = {
                nome: form.nome,
                descricao: (form.descricao || "").trim() || null,
                permissoes: form.permissoes || {},
              };
              if (form.id) {
                submit(
                  `/perfis/${form.id}`,
                  payload,
                  "Perfil atualizado com sucesso.",
                  "PUT",
                );
              } else {
                submit("/perfis/", payload, "Perfil cadastrado com sucesso.");
              }
            }}
          >
            <Field
              label="Nome do perfil"
              hint="É o nome que define o nível de acesso. Nomes fora desta lista não têm permissão no sistema."
            >
              <select
                required
                value={form.nome || ""}
                onChange={(e) => setForm({ ...form, nome: e.target.value })}
              >
                <option value="">Selecione o perfil</option>
                {form.nome && profileLevel(form.nome) === undefined && (
                  <option value={form.nome}>
                    {form.nome} (sem nível conhecido)
                  </option>
                )}
                {Object.entries(PROFILE_LEVELS).map(([nome, nivel]) => (
                  <option key={nome} value={nome}>
                    {nome} (nível {nivel})
                  </option>
                ))}
              </select>
            </Field>
            <Field label="Descrição">
              <textarea
                rows="3"
                maxLength="200"
                placeholder="Ex.: Gestor de obras"
                value={form.descricao || ""}
                onChange={(e) =>
                  setForm({ ...form, descricao: e.target.value })
                }
              />
            </Field>
            <FormError message={error} />
            <div className="modal-actions">
              <button type="button" className="secondary" onClick={closeModal}>
                Cancelar
              </button>
              <button className="primary" disabled={saving}>
                {saving
                  ? "Salvando..."
                  : form.id
                    ? "Salvar alterações"
                    : "Cadastrar perfil"}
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
              if (!isPositive2Decimals(form.quantidade)) {
                fail(`Quantidade deve ser maior que zero. ${DECIMAL_MSG}`);
                return;
              }
              if (
                movementType === "entrada" &&
                !isPositive2Decimals(form.valor_unitario)
              ) {
                fail(
                  "Entrada exige valor unitário maior que zero, para não diluir o custo médio.",
                );
                return;
              }
              if (
                form.valor_unitario !== "" &&
                form.valor_unitario !== undefined &&
                form.valor_unitario !== null &&
                !isPositive2Decimals(form.valor_unitario)
              ) {
                // Schema is Decimal12Positivo: 0 would 422 on saida too.
                fail(
                  `Valor unitário, quando informado, deve ser maior que zero. ${DECIMAL_MSG}`,
                );
                return;
              }
              if (isTransfer && !form.obra_destino_id) {
                fail("Selecione a obra de destino da transferência.");
                return;
              }
              if (
                isTransfer &&
                Number(form.obra_destino_id) === Number(form.obra_id)
              ) {
                fail("A obra de destino deve ser diferente da obra de origem.");
                return;
              }
              submit(
                "/movimentacoes/",
                {
                  obra_id: Number(form.obra_id),
                  material_id: Number(form.material_id),
                  tipo: movementType,
                  quantidade: Number(form.quantidade),
                  // Transfer legs carry the origin cost server-side; the
                  // client must not invent a value for them.
                  valor_unitario:
                    isTransfer ||
                    form.valor_unitario === "" ||
                    form.valor_unitario === undefined
                      ? null
                      : Number(form.valor_unitario),
                  obra_destino_id: isTransfer
                    ? Number(form.obra_destino_id)
                    : null,
                  documento: form.documento || null,
                  observacao: form.observacao || null,
                },
                isTransfer
                  ? "Transferência registrada nas duas obras."
                  : "Movimentação registrada; saldo atualizado pelo razão de estoque.",
              );
            }}
          >
            <div className="form-grid">
              <Field label={isTransfer ? "Obra de origem" : "Obra"}>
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
                  {activeMaterials.map((m) => (
                    <option key={m.id} value={m.id}>
                      {m.codigo} · {m.nome}
                    </option>
                  ))}
                </select>
              </Field>
              <Field label="Tipo de movimentação">
                <select
                  required
                  value={movementType}
                  onChange={(e) =>
                    setForm({
                      ...form,
                      tipo: e.target.value,
                      ...(e.target.value !== "transferencia_saida"
                        ? { obra_destino_id: "" }
                        : {}),
                    })
                  }
                >
                  <option value="entrada">Entrada</option>
                  <option value="saida">Saída</option>
                  <option value="transferencia_saida">
                    Transferência entre obras
                  </option>
                </select>
              </Field>
              <Field label="Quantidade">
                <input
                  required
                  type="number"
                  inputMode="decimal"
                  min="0.01"
                  step="0.01"
                  value={form.quantidade || ""}
                  onChange={(e) =>
                    setForm({ ...form, quantidade: e.target.value })
                  }
                />
              </Field>
              {isTransfer ? (
                <Field
                  label="Obra de destino"
                  hint="As duas pernas são gravadas juntas, pelo custo médio da origem."
                >
                  <select
                    required
                    value={form.obra_destino_id || ""}
                    onChange={(e) =>
                      setForm({ ...form, obra_destino_id: e.target.value })
                    }
                  >
                    <option value="">Selecione</option>
                    {data.obras
                      .filter((o) => String(o.id) !== String(form.obra_id))
                      .map((o) => (
                        <option key={o.id} value={o.id}>
                          {o.codigo} · {o.nome}
                        </option>
                      ))}
                  </select>
                </Field>
              ) : (
                <Field
                  label={
                    movementType === "entrada"
                      ? "Valor unitário (R$) *"
                      : "Valor unitário (R$)"
                  }
                  hint={
                    movementType === "entrada"
                      ? "Obrigatório na entrada: alimenta o custo médio."
                      : undefined
                  }
                >
                  <input
                    type="number"
                    inputMode="decimal"
                    min={movementType === "entrada" ? "0.01" : "0"}
                    step="0.01"
                    required={movementType === "entrada"}
                    value={form.valor_unitario ?? ""}
                    onChange={(e) =>
                      setForm({ ...form, valor_unitario: e.target.value })
                    }
                  />
                </Field>
              )}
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
            <FormError message={error} />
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
              if (!isPositive2Decimals(form.quantidade)) {
                fail(
                  `Quantidade solicitada deve ser maior que zero. ${DECIMAL_MSG}`,
                );
                return;
              }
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
                  {activeMaterials.map((m) => (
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
                inputMode="decimal"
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
            <FormError message={error} />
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
