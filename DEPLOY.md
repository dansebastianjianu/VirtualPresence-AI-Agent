# Running VirtuDan on a server

| What changes | What you do | What happens |
|---|---|---|
| Code | Push or merge to `main` | GitHub Actions tests it, builds the image and restarts the container |
| An answer | Reply to the bot on Telegram | Used from the next message, no restart |
| PDF or summary | Run `.\scripts\update-profile.ps1` | Used from the next message, no restart |

The PDF, the summary, `qa.db` and `.env` are private. They stay on your PC and on the server, never unencrypted in this public repository.

## Create an Oracle server with Terraform

This creates a free Ubuntu server and its network, with the right ports open. It tries the Arm server first (1 processor, 2 GB), then the AMD one (1 GB), and repeats every 10 minutes until Oracle has room. To use another server, skip to the next section.

1. **Create the key you will log in with.** Give it a passphrase if you like.

   ```powershell
   ssh-keygen -t ed25519 -f $HOME\.ssh\virtudan_oracle
   ```

2. **Give Terraform access to your Oracle account.** In the Oracle console, open Profile > My profile > API keys > Add API key. Choose "Generate API key pair", download the private key and select Add. Save the key as `C:\Users\<you>\.oci\oci_api_key.pem`. Copy the text that Oracle shows into a file named `config` in the same folder (no `.txt` at the end), and change its last line to `key_file=~/.oci/oci_api_key.pem`.

3. **Tell Terraform which account to use.** Create `infra\oracle\terraform.tfvars` with the `tenancy` value from that `config` file:

   ```
   tenancy_ocid = "ocid1.tenancy.oc1..your_value"
   ```

4. **Start it**, and leave the window open. The PC must stay awake.

   ```powershell
   cd infra\oracle
   .\create-server.ps1
   ```

   It prints the server's IP address when it succeeds. If Oracle says a network limit is reached, delete the unused networks (VCNs) that the console created earlier.

Running it again never changes or replaces a server that already exists. Keep `terraform.tfstate`, because it's how Terraform remembers what it created. These files and your keys stay on your PC. To delete the server on purpose, remove `prevent_destroy` from `main.tf` and run `terraform destroy`. This also deletes the saved answers, so back them up first.

## Set up the server, once

You need a server running Ubuntu or Oracle Linux, with a public IP address and ports 22, 80 and 443 open. The Terraform files above take care of this. If you create an Oracle server in the console instead, open 80 and 443 in the subnet's security list.

In the console, choose Ubuntu (login name `ubuntu`) or Oracle Linux 8, 9 or 10 (login name `opc`), and one of these shapes:

| Shape | Size | Good to know |
|---|---|---|
| `VM.Standard.E2.1.Micro` | 1 GB, 1/8 processor | Enough for VirtuDan. Under limits like these, it started in about 30 seconds and used about 170 MB. |
| `VM.Standard.A1.Flex` | 1 processor and 6 GB, or 2 GB if the console lets you change it | Plenty for VirtuDan. Can be out of stock. |

**Oracle can take back a free server that looks idle for 7 days** ([its rule](https://docs.oracle.com/en-us/iaas/Content/FreeTier/freetier_topic-Always_Free_Resources.htm)). On the Micro shape, idle means that processor and network use are both under 20%, which is likely for a quiet chat. On A1, memory use must also be under 20%, which is likely with 6 GB and less so with 2 GB. Back up the answers regularly (see "Look after it"), so that you can move to a new server without losing them.

The commands below run in PowerShell, from this folder.

1. **Create a key for GitHub.** Press Enter when asked for a passphrase.

   ```powershell
   ssh-keygen -t ed25519 -f $HOME\.ssh\virtudan_deploy
   ```

2. **Name the server** in `C:\Users\<you>\.ssh\config`. On Oracle Linux, write `opc` instead of `ubuntu`. Use the IP address and the key you chose when creating the server:

   ```
   Host virtudan
       HostName 203.0.113.10
       User ubuntu
       IdentityFile ~/.ssh/virtudan_oracle
   ```

3. **Prepare the server and allow the GitHub key.**

   ```powershell
   scp scripts/server-setup.sh virtudan:
   ssh virtudan "sh server-setup.sh"
   scp $HOME\.ssh\virtudan_deploy.pub virtudan:deploy.pub
   ssh virtudan "cat deploy.pub >> .ssh/authorized_keys && rm deploy.pub"
   ```

4. **Choose the public name.** A free name from [DuckDNS](https://www.duckdns.org) works. Point it to the server's IP address.

5. **Send the private files.** Put the PDF, the summary and your current `qa.db` in the `twin` folder. Add `SITE_ADDRESS=your-name.duckdns.org` to `.env`, then:

   ```powershell
   scp .env virtudan:virtudan/.env
   ssh virtudan "chmod 600 virtudan/.env"
   scp twin/qa.db virtudan:virtudan/twin/qa.db
   .\scripts\update-profile.ps1
   ```

   `qa.db` is only imported the first time. After that, the server's copy is the real one.

6. **Tell GitHub about the server**, in the repository under Settings > Secrets and variables > Actions.

   | Kind | Name | Value |
   |---|---|---|
   | Secret | `DEPLOY_SSH_KEY` | The content of `virtudan_deploy` (the file without `.pub`) |
   | Secret | `DEPLOY_KNOWN_HOSTS` | The output of `ssh-keyscan 203.0.113.10` |
   | Variable | `DEPLOY_USER` | `ubuntu`, or `opc` on Oracle Linux |
   | Variable | `DEPLOY_HOST` | The server's IP address |

7. **Stop the copy on your PC.** Only one copy can listen to the Telegram bot at a time.

8. **Deploy.** In the Actions tab, open "Test and deploy" and choose Run workflow. Later pushes to `main` deploy by themselves.

## Look after it

- **Back up the answers:** `.\scripts\backup-answers.ps1` saves a dated copy in `backups`. Do this regularly, because a free server can be taken back.
- **Keep an encrypted backup on GitHub:** install [age](https://github.com/FiloSottile/age) once with `winget install FiloSottile.age`, then run `.\scripts\backup-to-git.ps1` and push the `encrypted` folder. It holds the PDF, the summary and the server's latest answers. The first run creates the private key in `C:\Users\<you>\.virtudan\backup-key.txt`. Keep a copy in a password manager, because nothing can open the backups without it. If the key ever leaks, every backup already pushed can be read, since the repository is public.
- **Open an encrypted backup:** `.\scripts\restore-from-git.ps1` writes the files to `restored`.
- **Read the logs:** `ssh virtudan "cd virtudan && docker compose logs --tail 50 twin"`
- **Go back to an older version:** in the Actions tab, open the last good run and choose Re-run all jobs.
- **Move to a new server:** repeat the setup with your latest backup saved as `twin/qa.db`.
- **Never run `docker compose down -v`:** the `-v` deletes the saved answers.

## Try it on your PC

With Docker Desktop, `docker compose up --build` starts it at http://localhost:7860. Without Docker, `python VirtuDan.py` works as before and uses the `qa.db` next to it.
