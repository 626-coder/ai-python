
import config_loader

if __name__ == "__main__":
    print("1" + config_loader.get_str_env("BASE_URL"))