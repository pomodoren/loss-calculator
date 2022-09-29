import os
import json

from typing import Union, List
from datetime import datetime, timedelta
from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from pydantic import BaseModel
from jose import JWTError, jwt
from passlib.context import CryptContext


class User(BaseModel):
    """
    The `User` class implements a `BaseModel` for a user profile, in order to implement some
    security measures in the API.
    """

    username: str
    email: Union[str, None] = None
    full_name: Union[str, None] = None
    disabled: Union[bool, None] = None
    permissions: Union[List[str], None] = None


class Token(BaseModel):
    """
    The `Token` class implements a `BaseModel` for the access token needed to implement
    authorization in the API.
    """

    access_token: str
    token_type: str


class TokenData(BaseModel):
    """
    The `TokenData` class is a standard date class for implementation of the `OAuth` scheme.
    """

    username: Union[str, None] = None


class UserInDB(User):
    """
    The `UserInDB` class is the interface that implements hashed passwords in the `OAuth`
    scheme.
    """

    hashed_password: str


oauth2_scheme = OAuth2PasswordBearer(tokenUrl="token")


class UserHandler:
    """
    The `UserHandler` deals with the authorization of users in the API.

    Args:
        algorithm (str, default is `HS256`):
            The algorithm used to decode an access token.
        access_token_expire_minutes:
            The amount of time an access token is valid before it needs to be refreshed.

    Attributes:
        secret_key:
            The key to decode an access token.
        algorithm:
            The algorithm used to decode an access token.
        access_token_expire_minutes:
            The  amount of time an access token is valid before it needs to be refreshed.
        oauth2_scheme:
            Formats a token to a OAuth Password Bearer scheme.
        pwd_context:
            Password hash scheme.
        db:
            Database that contains all users that currently have access to the API.
    """

    def __init__(self, algorithm="HS256", access_token_expire_minutes=30):
        self.secret_key = os.environ.get("SECRET_KEY", None)
        if self.secret_key is None:
            raise ValueError("No secret key given...")

        self.algorithm = algorithm
        self.access_token_expire_minutes = access_token_expire_minutes
        self.oauth2_scheme = OAuth2PasswordBearer(tokenUrl="token")
        self.pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")
        self.db = self.load_users(os.environ.get("USER_FILE", None))

    @staticmethod
    def load_users(user_file):
        """
        Imports the JSON user file.

        Returns:
            User dictionary
        """

        if user_file is None:
            raise ValueError("No user file provided...")

        if os.path.exists(user_file):
            with open(user_file, "r") as f:
                config = json.load(f)
            return config

        raise ValueError(f"Data config not found in {user_file}. Writing empty config file...")

    def update_user_password(self, username, password):
        """
        Updates the password of a user and saves to the config file.

        Args:
            username (str):
                Username of the user.
            password (str):
                Updated password.
        """

        # Hash the password
        hashed_password = self.get_password_hash(password)

        # Update in db
        self.db[username]["hashed_password"] = hashed_password

        # Get the user file
        user_file = os.environ.get("USER_FILE", None)
        if user_file is None:
            raise ValueError("No user file provided...")

        with open(user_file, "w") as f:
            json.dump(self.db, f)

    def verify_password(self, plain_password, hashed_password):
        """
        Check if a password is the same as the hashed password.

        Args:
            plain_password:
                User's password
            hashed_password:
                User's hashed password

        Returns:
            True if the passwords match, otherwise False.
        """

        return self.pwd_context.verify(plain_password, hashed_password)

    def get_password_hash(self, password):
        """
        Hash a password

        Args:
            password:
                User's password

        Returns:
            Hashed password
        """

        return self.pwd_context.hash(password)

    def authenticate_user(self, username: str, password: str):
        """
        Authenticate a user, given a username and a password.

        Args:
            username:
                User's username.
            password:
                User's password.
        """

        user = self.get_user(username)
        if not user:
            return False, None
        if not self.verify_password(password, user.hashed_password):
            return False, None
        return True, user

    def get_user(self, username: str):
        """
        Find user in the user database.

        Args:
            username:
                User's username.

        Returns:
            `UserInDB` object if the user is found, otherwise `None`.
        """

        if username in self.db:
            user_dict = self.db[username]
            return UserInDB(**user_dict)

    async def get_current_user(self, token: str = Depends(oauth2_scheme)):
        """
        Get the current user, based on the access token. If the user is not found, raise an
        error.

        Args:
            token:
                Access token JSON according to the oauth2_scheme.

        Returns:
            The user object
        """

        credentials_exception = HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Could not validate credentials",
            headers={"WWW-Authenticate": "Bearer"},
        )
        try:
            payload = jwt.decode(token, self.secret_key, algorithms=[self.algorithm])
            username: str = payload.get("sub")
            if username is None:
                raise credentials_exception
            token_data = TokenData(username=username)
        except JWTError:
            raise credentials_exception
        user = self.get_user(username=token_data.username)
        if user is None:
            raise credentials_exception
        return user

    async def check_user_write_permission(self, token: Token = Depends(oauth2_scheme)):
        """
        Check if the current user has writing permissions. If not, raise an error.

        Args:
            token:
                Access token JSON according to the oauth2_scheme.

        Returns:
            The user object.
        """

        current_user = await self.get_current_active_user(token)
        if "write" not in current_user.permissions:
            raise HTTPException(status_code=400, detail="User has no permission")
        return current_user

    async def get_current_active_user(self, token: Token = Depends(oauth2_scheme)):
        """
        Check if the current user has an active status. If not, raise an error.

        Args:
            token:
                Access token JSON according to the oauth2_scheme.

        Returns:
            The user object.
        """

        current_user = await self.get_current_user(token)
        if current_user.disabled:
            raise HTTPException(status_code=400, detail="Inactive user")
        return current_user

    def create_access_token(self, data: dict, expires_delta: Union[timedelta, None] = None):
        """
        Create an access token based on some information.

        Args:
            data:
                Data that is encoded to the access token.
            expires_delta:
                Expiration time.

        Returns:
            The encoded access token.
        """

        to_encode = data.copy()
        if expires_delta:
            expire = datetime.utcnow() + expires_delta
        else:
            expire = datetime.utcnow() + timedelta(minutes=15)
        to_encode.update({"exp": expire})
        encoded_jwt = jwt.encode(to_encode, self.secret_key, algorithm=self.algorithm)
        return encoded_jwt
