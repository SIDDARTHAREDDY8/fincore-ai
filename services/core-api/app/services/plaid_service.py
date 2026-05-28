from plaid.api import plaid_api
from plaid.model.link_token_create_request import LinkTokenCreateRequest
from plaid.model.link_token_create_request_user import LinkTokenCreateRequestUser
from plaid.model.item_public_token_exchange_request import ItemPublicTokenExchangeRequest
from plaid.model.accounts_get_request import AccountsGetRequest
from plaid.model.products import Products
from plaid.model.country_code import CountryCode
from plaid import Configuration, ApiClient, Environment
from sqlalchemy.ext.asyncio import AsyncSession
from app.config import get_settings
from app.models.account import Account, AccountType
from app.models.user import User

settings = get_settings()

PLAID_ENV_MAP = {
    "sandbox": Environment.Sandbox,
    "development": Environment.Sandbox,   # no Development tier in this SDK version
    "production": Environment.Production,
}

configuration = Configuration(
    host=PLAID_ENV_MAP.get(settings.plaid_env, Environment.Sandbox),
    api_key={
        "clientId": settings.plaid_client_id,
        "secret": settings.plaid_secret,
    },
)


def get_plaid_client() -> plaid_api.PlaidApi:
    return plaid_api.PlaidApi(ApiClient(configuration))


async def create_link_token(user_id: str) -> dict:
    client = get_plaid_client()
    request = LinkTokenCreateRequest(
        user=LinkTokenCreateRequestUser(client_user_id=user_id),
        client_name="FinCore AI",
        products=[Products("transactions")],
        country_codes=[CountryCode("US")],
        language="en",
    )
    response = client.link_token_create(request)
    return {"link_token": response["link_token"], "expiration": str(response["expiration"])}


async def exchange_public_token(
    db: AsyncSession, user: User, public_token: str, institution_name: str
) -> Account:
    client = get_plaid_client()

    exchange_request = ItemPublicTokenExchangeRequest(public_token=public_token)
    exchange_response = client.item_public_token_exchange(exchange_request)
    access_token = exchange_response["access_token"]
    item_id = exchange_response["item_id"]

    accounts_request = AccountsGetRequest(access_token=access_token)
    accounts_response = client.accounts_get(accounts_request)
    plaid_account = accounts_response["accounts"][0]

    account_type_map = {
        "checking": AccountType.checking,
        "savings": AccountType.savings,
        "credit": AccountType.credit,
        "investment": AccountType.investment,
    }

    account = Account(
        user_id=user.id,
        plaid_item_id=item_id,
        plaid_account_id=plaid_account["account_id"],
        plaid_access_token=access_token,
        institution_name=institution_name,
        account_name=plaid_account["name"],
        account_type=account_type_map.get(
            str(plaid_account["subtype"]).lower(), AccountType.checking
        ),
        mask=plaid_account.get("mask"),
        current_balance=plaid_account["balances"].get("current", 0),
        available_balance=plaid_account["balances"].get("available", 0),
    )
    db.add(account)
    await db.commit()
    await db.refresh(account)
    return account
