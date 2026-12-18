from fastapi import FastAPI, Request, Depends, UploadFile, Form, File
from fastapi.staticfiles import StaticFiles
from pathlib import Path
from typing import Annotated
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
from typing import List
import pandas as pd
import ast
import logging
from app.auth import check_credentials, login_user, get_session, check_password, require_user, Session, create_session

BASE_DIR = Path(__file__).resolve().parent.parent
from app.structures import get_row, build_hash_index
from app.structures import SegmentTree, build_segment_tree_from_csv
from app.structures import analyze_pagerank
from app.structures.pagerank import edges as PAGERANK_EDGES
from app.structures import smooth_sort
from app.structures import max_threshold_with_at_least, bootstrap_interval, find_similar_profiles, detect_anomalies, FibonacciHeap

HASHCACHE = {}
STCACHE = {}
DEFAULT_ARRAY = [1, 5, 3, 9, 11, 6]

app = FastAPI()
templates = Jinja2Templates(directory=BASE_DIR / "templates")
app.mount("/static", StaticFiles(directory=BASE_DIR / "static"), name="static")


def show_algorithm_error(request: Request, error: Exception):
    if isinstance(error, KeyError):
        message = f"В CSV не найден столбец: {error.args[0]}. Проверьте название столбца."
    elif isinstance(error, pd.errors.EmptyDataError):
        message = "CSV-файл пустой или в нём отсутствуют заголовки столбцов."
    elif isinstance(error, pd.errors.ParserError):
        message = "Не удалось прочитать CSV-файл. Проверьте его формат и разделители."
    elif isinstance(error, (ValueError, RuntimeError)):
        message = str(error)
    else:
        logging.exception("Ошибка при выполнении алгоритма")
        message = "Не удалось обработать файл. Проверьте CSV и введённые параметры."

    return message


@app.get("/", response_class=HTMLResponse)
def root(request: Request):
    return templates.TemplateResponse(request=request, name='auth.html')



@app.get("/register", response_class=HTMLResponse)
def register_page(request: Request):
    return templates.TemplateResponse(request=request, name='register.html')

@app.post("/auth_check", response_class=HTMLResponse)
def auth_page(
        request: Request,
        login: Annotated[str, Form()] = '',
        password: Annotated[str, Form()] = '',
        session: Session = Depends(get_session)
):
    response = RedirectResponse(url=f"/main_page", status_code=303)
    if check_password(login, password, session):
        create_session(response, login)
        return response

    return templates.TemplateResponse(request=request, name='auth.html', context={"error": 'Ошибка пароля или логина'})

@app.post("/register")
def register_user(
        request: Request,
        login: Annotated[str, Form()] = '',
        password: Annotated[str, Form()] = '',
        session: Session = Depends(get_session)
):
    if check_credentials(login, session):
        error = 'Пользователь с этим логином уже существует'
        return templates.TemplateResponse(request=request, name='register.html', context={"error": error})
    login_user(login, password, session)
    response = RedirectResponse(url=f"/main_page", status_code=303)
    create_session(response, login)
    return response

@app.get("/main_page", response_class=HTMLResponse)
def main_page(request: Request):
    user = require_user(request)
    if isinstance(user, RedirectResponse):
        return user
    error = request.query_params.get("error")
    return templates.TemplateResponse(
        request=request,
        name='main_page.html',
        context={"error": error}
    )


@app.post("/main_page/upload")
def upload_file(request: Request, file: UploadFile = File(...)):
    user = require_user(request)
    if isinstance(user, RedirectResponse):
        return user
    user_dir = BASE_DIR / "uploads" / user
    user_dir.mkdir(parents=True, exist_ok=True)
    file_path = user_dir / file.filename
    with open(file_path, "wb") as f:
        f.write(file.file.read())

    return RedirectResponse(url=f"/main_page", status_code=303)

@app.get("/main_page/get_hashmap/get_row", response_class=HTMLResponse)
def hashmap_result(request: Request, transaction_id: str | None = None):
    user = require_user(request)
    if isinstance(user, RedirectResponse):
        return user
    row = get_row(str(BASE_DIR / "uploads" / user / "Retail_Transactions_Dataset.csv"), int(transaction_id), HASHCACHE.get(user, None))
    if row is None:
        return RedirectResponse(url=f"/main_page?error=Запрашиваемая транзакция не найдена", status_code=303)
    return templates.TemplateResponse(
        request=request,
        name='hashmap.html',
        context={"result": row}
    )

@app.get("/main_page/get_hashmap", response_class=HTMLResponse)
def hashmap(request: Request):
    user = require_user(request)
    file_path = BASE_DIR / "uploads" / user / "Retail_Transactions_Dataset.csv"
    if file_path.exists():
        hashmap = build_hash_index(str(file_path))
        HASHCACHE[user] = hashmap
        return templates.TemplateResponse(
            request=request,
            name='hashmap.html'
        )

    return RedirectResponse(url=f"/main_page?error=Не внесен необходимый файл retail_transactions", status_code=303)

@app.get("/main_page/get_segment_tree/get_result", response_class=HTMLResponse)
def segment_tree_result(request: Request, left: int = 0, right: int = 0):
    user = require_user(request)
    if isinstance(user, RedirectResponse):
        return user

    tree = STCACHE.get(user)
    if tree is None:
        return RedirectResponse(url=f"/main_page?error=Сначала создайте дерево", status_code=303)

    result = tree.query(left, right)

    if hasattr(tree, '_from_csv'):
        return templates.TemplateResponse(
            request=request,
            name='segmenttree.html',
            context={"result": result, "csv_file": "Retail_Transactions_Dataset.csv", "size": tree.n}
        )

    return templates.TemplateResponse(
        request=request,
        name='segmenttree.html',
        context={"result": result, "array": tree.array}
    )


@app.post("/main_page/get_segment_tree/upload")
def segment_tree_upload(request: Request, file: UploadFile = File(...)):
    user = require_user(request)
    if isinstance(user, RedirectResponse):
        return user
    user_dir = BASE_DIR / "uploads" / user
    user_dir.mkdir(parents=True, exist_ok=True)
    file_path = user_dir / file.filename
    with open(file_path, "wb") as f:
        f.write(file.file.read())
    tree = build_segment_tree_from_csv(str(file_path))
    STCACHE[user] = tree
    return templates.TemplateResponse(
        request=request,
        name='segmenttree.html',
        context={"csv_file": file.filename, "size": tree.n}
    )


@app.get("/main_page/get_segment_tree", response_class=HTMLResponse)
def segment_tree_page(request: Request):
    user = require_user(request)
    if isinstance(user, RedirectResponse):
        return user

    tree = STCACHE.get(user)
    if tree is None:
        file_path = BASE_DIR / "uploads" / user / "Retail_Transactions_Dataset.csv"
        if file_path.exists():
            tree = build_segment_tree_from_csv(str(file_path))
            STCACHE[user] = tree
            return templates.TemplateResponse(
                request=request,
                name='segmenttree.html',
                context={"csv_file": "Retail_Transactions_Dataset.csv", "size": tree.n}
            )
        else:
            tree = SegmentTree(DEFAULT_ARRAY)
            STCACHE[user] = tree
            return templates.TemplateResponse(
                request=request,
                name='segmenttree.html',
                context={"array": DEFAULT_ARRAY}
            )

    if hasattr(tree, '_from_csv'):
        return templates.TemplateResponse(
            request=request,
            name='segmenttree.html',
            context={"csv_file": "Retail_Transactions_Dataset.csv", "size": tree.n}
        )

    return templates.TemplateResponse(
        request=request,
        name='segmenttree.html',
        context={"array": tree.array}
    )


@app.post("/main_page/get_segment_tree", response_class=HTMLResponse)
def segment_tree_set_array(request: Request, array_input: Annotated[str, Form()] = ''):
    user = require_user(request)
    if isinstance(user, RedirectResponse):
        return user

    try:
        arr = [int(x.strip()) for x in array_input.split(',') if x.strip()]
        if not arr:
            raise ValueError
        tree = SegmentTree(arr)
        STCACHE[user] = tree
    except ValueError:
        return RedirectResponse(
            url=f"/main_page?error=Неверный формат массива",
            status_code=303
        )

    return templates.TemplateResponse(
        request=request,
        name='segmenttree.html',
        context={"array": arr}
    )

@app.get("/main_page/PageRank/get_result", response_class=HTMLResponse)
def page_rank(request: Request):
    user = require_user(request)
    if isinstance(user, RedirectResponse):
        return user

    return templates.TemplateResponse(
        request=request,
        name='segmenttree.html'
    )

@app.get("/main_page/PageRank", response_class=HTMLResponse)
def page_rank(request: Request):
    user = require_user(request)
    if isinstance(user, RedirectResponse):
        return user

    result = analyze_pagerank(PAGERANK_EDGES, personalized_node="A")

    return templates.TemplateResponse(
        request=request,
        name='pagerank.html',
        context={"result": result}
    )


@app.post("/main_page/PageRank/analyze", response_class=HTMLResponse)
def page_rank_analyze(
        request: Request,
        file: UploadFile = File(...),
        source_column: Annotated[str, Form()] = '',
        target_column: Annotated[str, Form()] = '',
        weight_column: Annotated[str, Form()] = '',
        personalized_node: Annotated[str, Form()] = '',
        damping: Annotated[float, Form()] = 0.85,
        max_iter: Annotated[int, Form()] = 100
):
    user = require_user(request)
    if isinstance(user, RedirectResponse):
        return user

    try:
        df = pd.read_csv(file.file)
        source_column = source_column.strip()
        target_column = target_column.strip()
        weight_column = weight_column.strip()
        personalized_node = personalized_node.strip()

        if not source_column or not target_column:
            raise ValueError("Укажите столбцы источника и назначения связи.")

        selected_columns = [source_column, target_column]
        if weight_column:
            selected_columns.append(weight_column)

        missing_columns = [column for column in selected_columns if column not in df.columns]
        if missing_columns:
            available_columns = ", ".join(str(column) for column in df.columns)
            raise ValueError(
                f"В CSV не найдены столбцы: {', '.join(missing_columns)}. "
                f"Доступные столбцы: {available_columns}"
            )

        graph_edges = []
        for row_number, row in df.iterrows():
            source = row[source_column]
            target = row[target_column]

            if pd.isna(source) or pd.isna(target):
                continue

            source = str(source).strip()
            target = str(target).strip()
            if not source or not target:
                continue

            weight = 1.0
            if weight_column:
                try:
                    weight = float(row[weight_column])
                except (TypeError, ValueError):
                    raise ValueError(
                        f"Некорректный вес связи в строке {row_number + 2}."
                    )

                if pd.isna(weight) or weight <= 0 or weight == float("inf"):
                    raise ValueError(
                        f"Вес связи в строке {row_number + 2} должен быть положительным числом."
                    )

            graph_edges.append((source, target, weight))

        result = analyze_pagerank(
            graph_edges,
            damping=damping,
            max_iter=max_iter,
            personalized_node=personalized_node or None
        )

        return templates.TemplateResponse(
            request=request,
            name='pagerank.html',
            context={"result": result}
        )
    except Exception as error:
        return templates.TemplateResponse(
            request=request,
            name='pagerank.html',
            context={"error": show_algorithm_error(request, error)}
        )


@app.get("/main_page/smoothsort", response_class=HTMLResponse)
def smoot_sort(request: Request):
    user = require_user(request)
    if isinstance(user, RedirectResponse):
        return user

    return templates.TemplateResponse(
        request=request,
        name='smoothsort.html'
    )

@app.post("/main_page/smoothsort/get_result", response_class=HTMLResponse)
def leonardo_heap_smooth_sort(request: Request, numbers: Annotated[List[int], Form()] = None):
    user = require_user(request)
    if isinstance(user, RedirectResponse):
        return user

    result = smooth_sort(numbers)

    return templates.TemplateResponse(
        request=request,
        name='smoothsort.html',
        context={"result": result}
    )


@app.get("/main_page/algorithms", response_class=HTMLResponse)
def algorithms_page(request: Request):
    user = require_user(request)
    if isinstance(user, RedirectResponse):
        return user

    return templates.TemplateResponse(
        request=request,
        name='algorithms.html'
    )


@app.get("/main_page/binary-search", response_class=HTMLResponse)
def binary_search_page(request: Request):
    user = require_user(request)
    if isinstance(user, RedirectResponse):
        return user

    return templates.TemplateResponse(
        request=request,
        name='binary_search.html'
    )


@app.post("/main_page/binary-search/analyze", response_class=HTMLResponse)
def binary_search_result(
        request: Request,
        file: UploadFile = File(...),
        column: Annotated[str, Form()] = '',
        min_count: Annotated[int, Form()] = 1
):
    user = require_user(request)
    if isinstance(user, RedirectResponse):
        return user

    try:
        df = pd.read_csv(file.file)
        values = pd.to_numeric(df[column], errors='coerce').dropna().tolist()
        result = max_threshold_with_at_least(values, min_count)

        return templates.TemplateResponse(
            request=request,
            name='binary_search.html',
            context={"result": result, "column": column}
        )
    except Exception as error:
        return templates.TemplateResponse(
            request=request,
            name='binary_search.html',
            context={"error": show_algorithm_error(request, error)}
        )


@app.post("/main_page/algorithms/fibonacci-heap", response_class=HTMLResponse)
def fibonacci_heap_example(
        request: Request,
        numbers: Annotated[str, Form()] = '',
        decrease_index: Annotated[str, Form()] = '',
        new_key: Annotated[str, Form()] = ''
):
    user = require_user(request)
    if isinstance(user, RedirectResponse):
        return user

    try:
        values = [int(value.strip()) for value in numbers.split(',') if value.strip()]
        if not values:
            raise ValueError("Введите хотя бы одно целое число.")

        heap = FibonacciHeap()
        nodes = [heap.insert(value) for value in values]
        minimum_before = heap.find_min()
        decrease_result = None

        if decrease_index.strip() or new_key.strip():
            if not decrease_index.strip() or not new_key.strip():
                raise ValueError("Для decrease-key заполните и индекс узла, и новый ключ.")

            index = int(decrease_index)
            key = int(new_key)
            if not 0 <= index < len(nodes):
                raise ValueError(f"Индекс узла должен быть от 0 до {len(nodes) - 1}.")

            old_key = nodes[index].key
            heap.decrease_key(nodes[index], key)
            decrease_result = {
                "index": index,
                "old_key": old_key,
                "new_key": key
            }

        minimum_after = heap.find_min()
        extraction_order = []
        while not heap.is_empty():
            extraction_order.append(heap.extract_min())

        result = {
            "inserted": values,
            "minimum_before": minimum_before,
            "minimum_after": minimum_after,
            "decrease": decrease_result,
            "extraction_order": extraction_order
        }

        return templates.TemplateResponse(
            request=request,
            name='algorithms.html',
            context={"method": "fibonacci_heap", "result": result}
        )
    except (ValueError, TypeError) as error:
        return templates.TemplateResponse(
            request=request,
            name='algorithms.html',
            context={"error": show_algorithm_error(request, error)}
        )


@app.post("/main_page/algorithms/bootstrap", response_class=HTMLResponse)
def bootstrap_result(
        request: Request,
        file: UploadFile = File(...),
        column: Annotated[str, Form()] = '',
        statistic: Annotated[str, Form()] = 'mean',
        repeats: Annotated[int, Form()] = 1000,
        group_column: Annotated[str, Form()] = ''
):
    user = require_user(request)
    if isinstance(user, RedirectResponse):
        return user

    try:
        df = pd.read_csv(file.file)

        if group_column:
            df[column] = pd.to_numeric(df[column], errors='coerce')
            values = df.groupby(group_column)[column].mean().dropna().tolist()
            unit = f"среднее по группам {group_column}"
        else:
            values = pd.to_numeric(df[column], errors='coerce').dropna().tolist()
            unit = "строка CSV"

        result = bootstrap_interval(values, repeats=repeats, statistic=statistic)

        return templates.TemplateResponse(
            request=request,
            name='algorithms.html',
            context={"method": "bootstrap", "result": result, "column": column, "unit": unit}
        )
    except Exception as error:
        return templates.TemplateResponse(
            request=request,
            name='algorithms.html',
            context={"error": show_algorithm_error(request, error)}
        )


@app.post("/main_page/algorithms/minhash", response_class=HTMLResponse)
def minhash_result(
        request: Request,
        file: UploadFile = File(...),
        entity_column: Annotated[str, Form()] = '',
        item_column: Annotated[str, Form()] = '',
        threshold: Annotated[float, Form()] = 0.5,
        num_perm: Annotated[int, Form()] = 128,
        bands: Annotated[int, Form()] = 32
):
    user = require_user(request)
    if isinstance(user, RedirectResponse):
        return user

    try:
        df = pd.read_csv(file.file)
        pairs = []

        for entity, item in df[[entity_column, item_column]].dropna().itertuples(index=False, name=None):
            if isinstance(item, str):
                try:
                    parsed_item = ast.literal_eval(item)
                    if isinstance(parsed_item, (list, tuple, set)):
                        for value in parsed_item:
                            pairs.append((entity, value))
                        continue
                except (ValueError, SyntaxError):
                    pass

            pairs.append((entity, item))

        result = find_similar_profiles(
            pairs,
            threshold=threshold,
            num_perm=num_perm,
            bands=bands
        )

        return templates.TemplateResponse(
            request=request,
            name='algorithms.html',
            context={"method": "minhash", "result": result}
        )
    except Exception as error:
        return templates.TemplateResponse(
            request=request,
            name='algorithms.html',
            context={"error": show_algorithm_error(request, error)}
        )


@app.post("/main_page/algorithms/isolation-forest", response_class=HTMLResponse)
def isolation_forest_result(
        request: Request,
        file: UploadFile = File(...),
        feature_columns: Annotated[str, Form()] = '',
        contamination: Annotated[str, Form()] = '0.01',
        n_estimators: Annotated[int, Form()] = 100
):
    user = require_user(request)
    if isinstance(user, RedirectResponse):
        return user

    try:
        df = pd.read_csv(file.file)
        columns = [column.strip() for column in feature_columns.split(',') if column.strip()]
        if not columns:
            raise ValueError("Введите хотя бы один столбец для анализа.")

        missing_columns = [column for column in columns if column not in df.columns]
        if missing_columns:
            available_columns = ", ".join(str(column) for column in df.columns)
            raise ValueError(
                f"В CSV не найдены столбцы: {', '.join(missing_columns)}. "
                f"Доступные столбцы: {available_columns}"
            )

        numeric_data = df[columns].apply(pd.to_numeric, errors='coerce')
        numeric_data = numeric_data.replace([float("inf"), float("-inf")], float("nan"))
        if numeric_data.notna().any(axis=1).sum() < 2:
            raise ValueError(
                "В выбранных столбцах должно быть минимум две строки с числовыми данными."
            )

        result = detect_anomalies(
            df,
            columns,
            contamination=contamination if contamination == 'auto' else float(contamination),
            n_estimators=n_estimators
        )

        return templates.TemplateResponse(
            request=request,
            name='algorithms.html',
            context={"method": "isolation", "result": result}
        )
    except Exception as error:
        return templates.TemplateResponse(
            request=request,
            name='algorithms.html',
            context={"error": show_algorithm_error(request, error)}
        )
