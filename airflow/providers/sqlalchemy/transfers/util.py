import sqlalchemy
from sqlalchemy.types import TypeEngine, UserDefinedType, NULLTYPE
import types
import inspect
from typing import Any
from typing import Optional
from typing import Set
from typing import Type
from typing import TypeVar

_T = TypeVar("_T")

def generic_type_affinity(ct):
        best_camelcase = None
        best_uppercase = None

        if not isinstance(ct, (TypeEngine, UserDefinedType)):
            return ct.__class__

        for t in ct.__class__.__mro__:
            if (
                t.__module__
                in (
                    "sqlalchemy.sql.sqltypes",
                    "sqlalchemy.sql.type_api",
                )
                and issubclass(t, TypeEngine)
                and t is not TypeEngine
                and t.__name__[0] != "_"
            ):
                if t.__name__.isupper() and not best_uppercase:
                    best_uppercase = t
                elif not t.__name__.isupper() and not best_camelcase:
                    best_camelcase = t

        return best_camelcase or best_uppercase or NULLTYPE.__class__

def inspect_func_args(fn):
    try:
        co_varkeywords = inspect.CO_VARKEYWORDS
    except AttributeError:
        # https://docs.python.org/3/library/inspect.html
        # The flags are specific to CPython, and may not be defined in other
        # Python implementations. Furthermore, the flags are an implementation
        # detail, and can be removed or deprecated in future Python releases.
        spec = compat.inspect_getfullargspec(fn)
        return spec[0], bool(spec[2])
    else:
        # use fn.__code__ plus flags to reduce method call overhead
        co = fn.__code__
        nargs = co.co_argcount
        return (
            list(co.co_varnames[:nargs]),
            bool(co.co_flags & co_varkeywords),
        )

def get_cls_kwargs(
    cls: type, *, _set: Optional[Set[str]] = None, raiseerr: bool = False
) -> Optional[Set[str]]:
    """  """
    toplevel = _set is None
    if toplevel:
        _set = set()
    assert _set is not None

    ctr = cls.__dict__.get("__init__", False)

    has_init = (
        ctr
        and isinstance(ctr, types.FunctionType)
        and isinstance(ctr.__code__, types.CodeType)
    )

    if has_init:
        names, has_kw = inspect_func_args(ctr)
        _set.update(names)

        if not has_kw and not toplevel:
            if raiseerr:
                raise TypeError(
                    f"given cls {cls} doesn't have an __init__ method"
                )
            else:
                return None
    else:
        has_kw = False

    if not has_init or has_kw:
        for c in cls.__bases__:
            if get_cls_kwargs(c, _set=_set) is None:
                break

    _set.discard("self")
    return _set

def constructor_copy(obj: _T, cls: Type[_T], *args: Any, **kw: Any) -> _T:
    """Instantiate cls using the __dict__ of obj as constructor arguments.
    Uses inspect to match the named arguments of ``cls``.
    """

    names = get_cls_kwargs(cls)
    kw.update(
        (k, obj.__dict__[k]) for k in names.difference(kw) if k in obj.__dict__
    )
    return cls(*args, **kw)

def as_generic(ct, allow_nulltype=False):
    if (
            not allow_nulltype
            and generic_type_affinity(ct) == NULLTYPE.__class__
    ):
        raise NotImplementedError(
            "Default TypeEngine.as_generic() "
            "heuristic method was unsuccessful for {}. A custom "
            "as_generic() method must be implemented for this "
            "type class.".format(
                self.__class__.__module__ + "." + self.__class__.__name__
            )
        )

    return constructor_copy(ct, generic_type_affinity(ct))

as_generic = (lambda x: x.as_generic(x)) if sqlalchemy.__version__ >= '1.4' else as_generic

def has_table(engine, table_name, schema):
    """ """
    if sqlalchemy.__version__ >= "1.4":
        inspector = sqlalchemy.inspect(engine)
        return inspector.has_table(table_name, schema)
    else:
        return engine.dialect.has_table(engine, table_name, schema)