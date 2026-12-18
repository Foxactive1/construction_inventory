# app/services/exceptions.py

class ServiceException(Exception):
    """Exceção base para todos os erros da camada de serviços."""
    pass

class NotFoundError(ServiceException):
    """Recurso solicitado não foi encontrado no banco de dados."""
    pass

class DuplicateError(ServiceException):
    """Tentativa de criar/atualizar recurso com valor único já existente."""
    pass

class ValidationError(ServiceException):
    """Dados inválidos ou regra de negócio violada."""
    pass

class InsufficientStockError(ServiceException):
    """Saldo em estoque insuficiente para a operação solicitada."""
    pass

class InvalidStatusTransitionError(ServiceException):
    """Transição de status não permitida para o estado atual."""
    pass

class UnauthorizedError(ServiceException):
    """Usuário não tem permissão para executar a ação."""
    pass

# NOVO: Exceções adicionais para segurança e validação
class PermissionDeniedError(ServiceException):
    """Usuário autenticado mas sem permissão para a ação."""
    pass

class RateLimitError(ServiceException):
    """Limite de requisições excedido."""
    pass

class WeakPasswordError(ValidationError):
    """Senha não atende aos requisitos mínimos de segurança."""
    pass

class InvalidEmailError(ValidationError):
    """Email com formato inválido."""
    pass

class TransactionError(ServiceException):
    """Erro em transação do banco de dados."""
    pass
